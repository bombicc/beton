"""The home screen: a calendar next to one open day."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Path, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import select

from beton.calendar import days_in_month, get_squares, read_plan
from beton.database import Database, find
from beton.files import get_attachments
from beton.jobs import events_on
from beton.tables import DayRating, HabitCheck, JournalPage, PlanItem, ReviewAnswer, Task
from beton.tasks import follow_plan, open_tasks, put_into_plan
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
    return open_day(request, database, date.today())


@router.get("/day/{day}")
def open_day(request: Request, database: Database, day: date):
    """Show a day. Clicking a square only needs the day itself, not the whole page."""
    page = database.get(JournalPage, day)
    answers = select(ReviewAnswer).where(ReviewAnswer.day == day, ReviewAnswer.text != "")
    context = (
        get_plan(database, day)
        | get_habits(database, day)
        | {
            "text": page.text if page else "",
            "attachments": get_attachments(database, day),
            "answers": database.exec(answers).all(),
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
def add_to_plan(request: Request, database: Database, day: date, text: Annotated[str, Form()]):
    if item := read_plan(text, day):
        database.add(item)
        database.commit()
    return show_plan(request, database, day)


@router.post("/day/{day}/plan/task/{task_id}")
def plan_task(request: Request, database: Database, day: date, task_id: int):
    put_into_plan(database, find(database, Task, task_id), day)
    return show_plan(request, database, day)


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
    item.done = False
    follow_plan(database, item, removed=True)
    database.delete(item)
    database.commit()
    return show_plan(request, database, day)


@router.put("/day/{day}/journal")
def write_journal(database: Database, day: date, text: Annotated[str, Form()] = ""):
    database.merge(JournalPage(day=day, text=text))
    database.commit()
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
    database.merge(DayRating(day=day, **ratings.model_dump()))
    database.commit()
    return Response(status_code=204)


def get_plan(database: Database, day: date) -> dict:
    items = database.exec(
        select(PlanItem)
        .where(PlanItem.day == day)
        .order_by(PlanItem.start.is_(None), PlanItem.start, PlanItem.id)
    ).all()
    return {
        "day": day,
        "items": items,
        "square": get_squares(database, [day])[0],
        "events": events_on(database, day),
        "tasks": open_tasks(database) if day >= date.today() else [],
    }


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
