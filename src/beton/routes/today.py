"""The home screen: a calendar next to one open day."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, Path, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlmodel import select

from beton.calendar import days_in_month, get_squares, read_plan
from beton.database import Database, find, is_unused, save_row
from beton.files import get_attachments
from beton.jobs import events_on
from beton.preferences import is_first_start, load_preferences
from beton.tables import DayRating, HabitCheck, JournalPage, PlanItem, ReviewAnswer, Task
from beton.tasks import follow_plan, open_tasks, put_into_plan, task_of
from beton.templating import render

router = APIRouter()

Year = Annotated[int, Path(ge=1900, le=2999)]
Month = Annotated[int, Path(ge=1, le=12)]


class Ratings(BaseModel):
    mood: int | None = Field(default=None, ge=1, le=5)
    energy: int | None = Field(default=None, ge=1, le=5)
    sleep: float | None = Field(default=None, ge=0, le=24)


@router.get("/")
def today(request: Request, database: Database):
    if is_first_start():
        return RedirectResponse("/welcome")
    return open_day(request, database, date.today())


@router.get("/day/{day}")
def open_day(request: Request, database: Database, day: date):
    """Show a day. Clicking a square only needs the day itself, not the whole page."""
    page = database.get(JournalPage, day)
    context = (
        get_plan(database, day)
        | get_habits(database, day)
        | {
            "text": page.text if page else "",
            "attachments": get_attachments(database, day),
            "answers": given_answers(database, day),
        }
    )
    if "HX-Request" in request.headers:
        return render(request, "day.html", **context)
    return render(request, "today.html", **context, **get_month(database, day.year, day.month))


@router.get("/calendar/{year}/{month}")
def month(request: Request, database: Database, year: Year, month: Month):
    return render(request, "month.html", **get_month(database, year, month))


@router.get("/calendar/{year}")
def year(request: Request, database: Database, year: Year):
    months = [get_squares(database, days_in_month(year, number)) for number in range(1, 13)]
    return render(request, "year.html", year=year, months=months)


@router.post("/day/{day}/plan")
def add_to_plan(
    request: Request,
    database: Database,
    day: date,
    text: Annotated[str, Form()],
    done: Annotated[bool, Form()] = False,
):
    """Add an item. On a past day it is something you did, so it is done already."""
    if item := read_plan(text, day):
        item.done = done or day < date.today()
        database.add(item)
        database.commit()
    return show_plan(request, database, day)


@router.post("/day/{day}/plan/task/{task_id}")
def plan_task(request: Request, database: Database, day: date, task_id: int):
    put_into_plan(database, find(database, Task, task_id), day)
    return show_plan(request, database, day)


@router.post("/day/{day}/plan/again/{item_id}")
def plan_again(request: Request, database: Database, day: date, item_id: int):
    """Give an unfinished item another day. The old day stays as it was."""
    old = find(database, PlanItem, item_id)
    new = PlanItem(day=day, title=old.title, start=old.start, end=old.end)
    database.add(new)
    database.flush()  # gives the item its id
    if task := task_of(database, old):
        task.plan_id = new.id
        database.add(task)
    database.commit()
    return show_plan(request, database, day)


@router.put("/plan/{item_id}")
def edit_plan(request: Request, database: Database, item_id: int, text: Annotated[str, Form()]):
    item = find(database, PlanItem, item_id)
    if corrected := read_plan(text, item.day):
        item.title, item.start, item.end = corrected.title, corrected.start, corrected.end
        database.add(item)
        database.commit()
    return show_plan(request, database, item.day)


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
    database.delete(item)
    database.commit()
    return show_plan(request, database, day)


@router.put("/day/{day}/journal")
def write_journal(database: Database, day: date, text: Annotated[str, Form()] = ""):
    save_row(database, JournalPage(day=day, text=text))
    return Response(status_code=204)


@router.post("/day/{day}/habit")
def switch_habit(request: Request, database: Database, day: date, habit: Annotated[str, Form()]):
    check = database.get(HabitCheck, (day, habit))
    if check:
        database.delete(check)
    else:
        database.add(HabitCheck(day=day, habit=habit))
    database.commit()
    checked = {habit} if not check else set()
    return render(request, "habit.html", day=day, habit=habit, checked=checked)


@router.put("/day/{day}/ratings")
def rate_day(database: Database, day: date, ratings: Annotated[Ratings, Form()]):
    save_row(database, DayRating(day=day, **ratings.model_dump()))
    return Response(status_code=204)


def get_plan(database: Database, day: date) -> dict:
    items = database.exec(
        select(PlanItem)
        .where(PlanItem.day == day)
        .order_by(PlanItem.start.is_(None), PlanItem.start, PlanItem.id)
    ).all()
    unfinished = get_unfinished(database, day) if day >= date.today() else []
    offered = {item.id for item in unfinished}
    tasks = open_tasks(database) if day >= date.today() else []
    return {
        "day": day,
        "items": items,
        "plan_is_unused": is_unused(database, PlanItem),
        "square": get_squares(database, [day])[0],
        "events": events_on(database, day),
        "unfinished": unfinished,
        "tasks": [task for task in tasks if task.plan_id not in offered],
    }


def get_unfinished(database: Database, day: date) -> list[PlanItem]:
    """What stayed undone the day before and isn't in this day's plan yet."""
    planned = select(PlanItem.title).where(PlanItem.day == day)
    return database.exec(
        select(PlanItem)
        .where(PlanItem.day == day - timedelta(days=1), ~PlanItem.done)
        .where(PlanItem.title.not_in(planned))
        .order_by(PlanItem.id)
    ).all()


def given_answers(database: Database, day: date) -> list[ReviewAnswer]:
    """The day's answers in the order of the questions, then those to questions since removed."""
    answers = select(ReviewAnswer).where(ReviewAnswer.day == day, ReviewAnswer.text != "")
    order = load_preferences().questions
    return sorted(
        database.exec(answers),
        key=lambda answer: order.index(answer.question) if answer.question in order else len(order),
    )


def get_habits(database: Database, day: date) -> dict:
    checks = select(HabitCheck.habit).where(HabitCheck.day == day)
    return {
        "checked": set(database.exec(checks)),
        "rating": database.get(DayRating, day) or DayRating(day=day),
    }


def get_month(database: Database, year: int, month: int) -> dict:
    return {
        "year": year,
        "month": month,
        "squares": get_squares(database, days_in_month(year, month)),
    }


def show_plan(request: Request, database: Database, day: date):
    """The updated plan, together with the day's square on the calendar."""
    return render(request, "plan.html", update_square=True, **get_plan(database, day))
