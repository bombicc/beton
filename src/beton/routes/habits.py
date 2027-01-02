"""The habits page."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from beton.calendar import days_in_week
from beton.database import Database, is_unused
from beton.habits import (
    WEEKS_BEFORE,
    count_streak,
    days_checked,
    habit_week,
    rating_weeks,
    switch_habit,
    weeks_before,
)
from beton.preferences import change_preferences, load_preferences
from beton.tables import HabitCheck, Score, Sleep
from beton.templating import render

router = APIRouter()


@router.get("")
def habits(request: Request, database: Database):
    done = {habit: days_checked(database, habit) for habit in load_preferences().habits}
    rows = [habit_week(habit, days) for habit, days in done.items()]
    return render(
        request,
        "habits.html",
        summary=summarise(sum(int(row.so_far) for row in rows)),
        week=days_in_week(date.today()),
        habits=rows,
        ratings=rating_weeks(database),
        earlier={
            habit: (weeks_before(days, WEEKS_BEFORE), count_streak(days))
            for habit, days in done.items()
            if days and (min(days) < days_in_week(date.today())[0] or count_streak(days) > 1)
        },
        habits_are_unused=is_unused(database, HabitCheck),
        ratings_are_unused=is_unused(database, Score) and is_unused(database, Sleep),
    )


@router.post("/days/{day}")
def tick_day(database: Database, day: date, habit: Annotated[str, Form()]):
    switch_habit(database, habit, day)
    return RedirectResponse("/habits", status_code=303)


@router.post("/sleep")
def add_sleep():
    return change_sleep(sleep=True)


@router.put("/sleep")
def choose_enough_sleep(hours: Annotated[float, Form(ge=1, le=24)]):
    """Insights compares your nights with this."""
    return change_sleep(good_sleep=hours)


@router.delete("/sleep")
def remove_sleep():
    return change_sleep(sleep=False)


def change_sleep(**changes):
    change_preferences(**changes)
    return RedirectResponse("/habits", status_code=303)


def summarise(ticked: int) -> tuple[int, str]:
    if not ticked:
        return 0, "No habits ticked off yet this week"
    return ticked, f"{'habit' if ticked == 1 else 'habits'} ticked off this week"
