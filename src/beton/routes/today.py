"""The home screen: a calendar next to one open day."""

import json
from collections.abc import Collection
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Form, Path, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import aliased
from sqlmodel import func, select

from beton.calendar import (
    Square,
    days_in_month,
    days_in_week,
    get_days,
    get_squares,
    planned_items,
    tasks_by_day,
    today_or_first,
)
from beton.database import Database, find, is_unused, save_row
from beton.files import get_attachments
from beton.habits import switch_habit
from beton.jobs import events_on
from beton.look_back import Period, under_calendar
from beton.preferences import change_preferences, is_first_start, load_preferences
from beton.reading import read_day, read_plan, write_day
from beton.repeats import (
    came_back_on,
    change_item,
    fill_days,
    made_by_repeats,
    repeats_on,
    skip_day,
)
from beton.tables import HabitCheck, JournalPage, PlanItem, ReviewAnswer, Score, Sleep, Task
from beton.tasks import (
    follow_plan,
    open_tasks,
    put_into_plan,
    switch_task,
    task_of,
)
from beton.templating import render

router = APIRouter()

Year = Annotated[int, Path(ge=1900, le=2999)]
Month = Annotated[int, Path(ge=1, le=12)]
CalendarDay = Annotated[date, Path(ge=date(1900, 1, 1), le=date(2999, 12, 31))]


@router.get("/")
def today(request: Request, database: Database):
    if is_first_start():
        return RedirectResponse("/welcome")
    return open_day(request, database, date.today())


@router.get("/day/{day}")
def open_day(request: Request, database: Database, day: CalendarDay):
    """Show a day. Clicking a square only needs the day itself, not the whole page."""
    is_part = "HX-Request" in request.headers
    calendar = {} if is_part else get_calendar(request, database, day)
    page = database.get(JournalPage, day)
    context = (
        get_plan(database, day)
        | get_habits(database, day)
        | {
            "text": page.text if page else "",
            "attachments": get_attachments(database, day),
            "answers": given_answers(database, day),
            "still_up": day == date.today() and datetime.now().hour < 4,
        }
    )
    return render(request, "day.html" if is_part else "today.html", **context, **calendar)


@router.get("/calendar/week/{day}")
def week(request: Request, database: Database, day: CalendarDay):
    remember_view(request, "week")
    return render(request, "week.html", **get_week(database, day))


@router.get("/calendar/{year}/{month}")
def month(request: Request, database: Database, year: Year, month: Month):
    remember_view(request, "month")
    return render(request, "month.html", **get_month(database, year, month))


@router.get("/calendar/{year}")
def year(request: Request, database: Database, year: Year):
    remember_view(request, "year")
    return render(request, "year.html", **get_year(database, year))


@router.post("/day/{day}/plan")
def add_to_plan(
    request: Request,
    database: Database,
    day: date,
    text: Annotated[str, Form()],
    open_day: Annotated[date | None, Form(alias="open")] = None,
):
    """Add an item. On a past day it is something you did, so it is done already.

    Quick add can do it while another day is open, which stays open.
    """
    is_over = day < date.today()
    words, other_day = (text, None) if is_over else read_day(text, day)
    if item := read_plan(words, other_day or day):
        item.done = item.day < date.today()
        database.add(item)
        database.commit()
    open_day = open_day or day
    answer = show_plan(request, database, open_day, changed={open_day, other_day or day})
    if other_day not in (None, day):
        answer.headers["HX-Trigger"] = json.dumps({"tell": f"Added to {write_day(other_day)}"})
    return answer


@router.get("/day/{day}/plan")
def only_plan(request: Request, database: Database, day: CalendarDay):
    """Show the plan again, after a task was added that may belong to it."""
    return show_plan(request, database, day)


@router.post("/day/{day}/plan/task/{task_id}")
def plan_task(request: Request, database: Database, day: date, task_id: int):
    put_into_plan(database, find(database, Task, task_id), day)
    return show_plan(request, database, day)


@router.post("/day/{day}/plan/task/{task_id}/done")
def tick_task(request: Request, database: Database, day: date, task_id: int):
    """On a past day it is something you did then."""
    task = find(database, Task, task_id)
    changed = {day, date.today(), task.done_on or day}
    switch_task(database, task, day)
    return show_plan(request, database, day, changed)


@router.post("/day/{day}/plan/again/{item_id}")
def plan_again(request: Request, database: Database, day: date, item_id: int):
    """Give an unfinished item another day. A day that is over stays as it was."""
    old = find(database, PlanItem, item_id)
    if old.day >= date.today():
        return move_to_day(request, database, item_id, day, open_day=day)
    new = PlanItem(day=day, title=old.title, start=old.start, end=old.end)
    database.add(new)
    database.flush()  # gives the item its id
    if task := task_of(database, old):
        task.plan_id = new.id
        database.add(task)
    database.commit()
    return show_plan(request, database, day)


@router.put("/plan/{item_id}")
def edit_plan(
    request: Request,
    database: Database,
    item_id: int,
    text: Annotated[str, Form()],
    every: Annotated[Literal["never", "daily", "weekdays", "weekly"] | None, Form()] = None,
    day: Annotated[date | None, Form()] = None,
    later: Annotated[bool, Form()] = False,
):
    """Correct an item, how often it repeats, and move it if another day was picked.

    When it repeats, the days after it change too if you chose that.
    """
    item = find(database, PlanItem, item_id)
    old_day = item.day
    new_day = day or old_day
    changed = {old_day, new_day}
    task = task_of(database, item)
    if task:
        every = None  # a task is done once
    if corrected := read_plan(text, old_day):
        if task and corrected.title != item.title:
            task.title = corrected.title
            database.add(task)
        if change_item(database, item, corrected, every, new_day, later):
            around = {*days_in_month(old_day.year, old_day.month), *days_in_week(old_day)}
            around |= {*days_in_month(new_day.year, new_day.month), *days_in_week(new_day)}
            fill_days(database, min(around), max(around))
            changed |= around
    answer = show_plan(request, database, old_day, changed)
    if day not in (None, old_day):
        answer.headers["HX-Trigger"] = json.dumps({"tell": f"Moved to {write_day(day)}"})
    return answer


@router.post("/plan/{item_id}/move")
def move_to_day(
    request: Request,
    database: Database,
    item_id: int,
    day: Annotated[date, Form()],
    open_day: Annotated[date | None, Form(alias="open")] = None,
):
    """Give an item another day. The open day can be a third one, and stays open."""
    item = find(database, PlanItem, item_id)
    old_day, item.day = item.day, day
    database.add(item)
    database.commit()
    return show_plan(request, database, open_day or old_day, changed={old_day, day})


@router.post("/plan/{item_id}/done")
def switch_done(request: Request, database: Database, item_id: int):
    item = find(database, PlanItem, item_id)
    item.done = not item.done
    database.add(item)
    follow_plan(database, item)
    database.commit()
    return show_plan(request, database, item.day)


@router.delete("/plan/{item_id}")
def remove_from_plan(request: Request, database: Database, item_id: int):
    item = find(database, PlanItem, item_id)
    day = item.day
    if task := task_of(database, item):
        task.plan_id = None
        database.add(task)
    skip_day(database, item)
    database.delete(item)
    database.commit()
    return show_plan(request, database, day)


@router.put("/day/{day}/journal")
def write_journal(database: Database, day: date, text: Annotated[str, Form()] = ""):
    save_row(database, JournalPage(day=day, text=text))
    return Response(status_code=204)


@router.post("/day/{day}/habit")
def tick_habit(request: Request, database: Database, day: date, habit: Annotated[str, Form()]):
    checked = {habit} if switch_habit(database, habit, day) else set()
    square = get_squares(database, [day])[0]
    return render(request, "habit.html", day=day, habit=habit, checked=checked, changed=square)


@router.put("/day/{day}/rating")
def rate_day(
    database: Database,
    day: date,
    rating: Annotated[str, Form()],
    score: Annotated[int | None, Form(ge=1, le=5)] = None,
):
    save_row(database, Score(day=day, rating=rating, score=score))
    return Response(status_code=204)


@router.put("/day/{day}/sleep")
def write_sleep(
    database: Database, day: date, hours: Annotated[float | None, Form(ge=0, le=24)] = None
):
    save_row(database, Sleep(day=day, hours=hours))
    return Response(status_code=204)


def get_plan(database: Database, day: date) -> dict:
    today = date.today()
    is_over = day < today
    fill_days(database, day if is_over else day - timedelta(days=1), day)
    has_started = today <= day <= today + timedelta(days=1)  # so its day before has too
    tasks = [] if is_over else open_tasks(database)
    own_tasks = tasks_by_day(database, day, day)[day]
    unfinished = get_unfinished(database, day) if has_started else []
    shown = {task.plan_id for task in own_tasks}
    unfinished = [item for item in unfinished if item.id not in shown]
    offered = {item.id for item in unfinished}
    square = get_squares(database, [day])[0]
    return {
        "day": day,
        "day_before": day - timedelta(days=1),
        "items": planned_items(database, day),
        "repeats": repeats_on(database, day),
        "from_tasks": set(database.exec(select(Task.plan_id))),
        "plan_is_unused": is_unused(database, PlanItem),
        "square": square,
        "next_step": get_next_step(database, square),
        "events": events_on(database, day),
        "unfinished": unfinished,
        "own_tasks": own_tasks,
        "tasks": [task for task in tasks if task not in own_tasks and task.plan_id not in offered],
    }


def get_next_step(database: Database, square: Square) -> Literal["add", "tick", "write", ""]:
    """What to try next on your very first day. The place for it says so, until you did it."""
    used = (PlanItem.day, HabitCheck.day, JournalPage.day)
    before = (database.exec(select(day).where(day < square.day).limit(1)).first() for day in used)
    if square.day != date.today() or any(before):
        return ""
    if not square.done:
        return "tick" if square.planned else "add"
    page = database.get(JournalPage, square.day)
    return "" if page and page.text.strip() else "write"


def get_unfinished(database: Database, day: date) -> list[PlanItem]:
    """What stayed undone in the week before, unless you planned it again or did it since."""
    later = aliased(PlanItem)
    same = func.plain(later.title) == func.plain(PlanItem.title)
    by_you = (later.day <= day) | later.id.not_in(made_by_repeats())  # not next week's copy
    planned_again = select(later.id).where(same, later.day > PlanItem.day, by_you)
    finished = select(Task.id).where(Task.plan_id == PlanItem.id, Task.done_on.is_not(None))
    undone = (
        select(PlanItem)
        .where(PlanItem.day.between(day - timedelta(days=7), day - timedelta(days=1)))
        .where(~PlanItem.done, ~planned_again.exists(), ~finished.exists())
        .where(PlanItem.id.not_in(came_back_on(day)))
        .order_by(PlanItem.day, PlanItem.id)
    )
    return database.exec(undone).all()


def given_answers(database: Database, day: date) -> list[ReviewAnswer]:
    """The day's answers in the order of the questions, then those to questions since removed."""
    answers = select(ReviewAnswer).where(ReviewAnswer.day == day)
    order = load_preferences().questions
    return sorted(
        [answer for answer in database.exec(answers) if answer.text.strip()],
        key=lambda answer: order.index(answer.question) if answer.question in order else len(order),
    )


def get_habits(database: Database, day: date) -> dict:
    checks = select(HabitCheck.habit).where(HabitCheck.day == day)
    scores = select(Score.rating, Score.score).where(Score.day == day)
    slept = database.get(Sleep, day)
    return {
        "checked": set(database.exec(checks)),
        "scores": dict(database.exec(scores).all()),
        "slept": slept.hours if slept else None,
    }


def view_setting(request: Request) -> str:
    """A phone and a computer can share a journal. Each keeps its own view of the calendar."""
    return "phone_view" if "Mobi" in request.headers.get("User-Agent", "") else "view"


def remember_view(request: Request, view: str) -> None:
    """The calendar opens the way you left it."""
    setting = view_setting(request)
    if getattr(load_preferences(), setting) != view:
        change_preferences(**{setting: view})


def get_calendar(request: Request, database: Database, day: date) -> dict:
    view = getattr(load_preferences(), view_setting(request))
    if view == "week":
        return get_week(database, day) | {"view": view}
    if view == "year":
        return get_year(database, day.year) | {"view": view}
    return get_month(database, day.year, day.month) | {"view": view}


def get_year(database: Database, year: int) -> dict:
    return {
        "year": year,
        "months": [get_squares(database, days_in_month(year, number)) for number in range(1, 13)],
        "near": today_or_first(days_in_month(year, date.today().month)),
        "story": under_calendar(database, Period(year)),
    }


def get_month(database: Database, year: int, month: int) -> dict:
    days = days_in_month(year, month)
    fill_days(database, days[0], days[-1])
    return {
        "year": year,
        "month": month,
        "squares": get_squares(database, days),
        "near": today_or_first(days),
        "story": under_calendar(database, Period(year, month)),
    }


def get_week(database: Database, day: date) -> dict:
    days = days_in_week(day)
    fill_days(database, days[0], days[-1])
    return {
        "week": get_days(database, days),
        "week_events": {day: events_on(database, day) for day in days},
        "back": days[0] - timedelta(days=7),
        "next": days[0] + timedelta(days=7),
        "near": days[3],  # a week belongs to the month that has most of it
    }


def show_plan(
    request: Request, database: Database, day: date, changed: Collection[date] | None = None
):
    """The updated plan, together with the changed days on the calendar."""
    updates = get_days(database, changed or {day})
    return render(request, "plan.html", updates=updates, **get_plan(database, day))
