"""The habits page."""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from beton.database import Database, is_unused
from beton.habits import count_streak, days_checked, habit_row, rating_rows
from beton.preferences import change_preferences, load_preferences
from beton.tables import HabitCheck, Score, Sleep
from beton.templating import render

router = APIRouter()


@router.get("")
def habits(request: Request, database: Database):
    rows = {}
    for habit in load_preferences().habits:
        days = days_checked(database, habit)
        rows[habit] = count_streak(days), habit_row(days)
    longest = max((streak for streak, _cells in rows.values()), default=0)
    return render(
        request,
        "habits.html",
        summary=summarise(longest),
        habits=rows,
        ratings=rating_rows(database),
        habits_are_unused=is_unused(database, HabitCheck),
        ratings_are_unused=is_unused(database, Score) and is_unused(database, Sleep),
    )


@router.post("/sleep")
def add_sleep():
    return change_sleep(sleep=True)


@router.put("/sleep")
def choose_enough_sleep(hours: Annotated[int, Form(ge=1, le=24)]):
    """Insights compares your nights with this."""
    return change_sleep(good_sleep=hours)


@router.delete("/sleep")
def remove_sleep():
    return change_sleep(sleep=False)


def change_sleep(**changes):
    change_preferences(**changes)
    return RedirectResponse("/habits", status_code=303)


def summarise(longest: int) -> tuple[int, str]:
    if not longest:
        return 0, "No streak right now"
    return longest, f"{'day' if longest == 1 else 'days'} in a row is your best streak right now"
