"""The habits page."""

from fastapi import APIRouter, Request

from beton.database import Database
from beton.habits import count_streak, days_checked, habit_row, rating_rows
from beton.preferences import load_preferences
from beton.templating import render

router = APIRouter()


@router.get("")
def habits(request: Request, database: Database):
    checked = {habit: days_checked(database, habit) for habit in load_preferences().habits}
    return render(
        request,
        "habits.html",
        habits={habit: (count_streak(days), habit_row(days)) for habit, days in checked.items()},
        ratings=rating_rows(database),
    )
