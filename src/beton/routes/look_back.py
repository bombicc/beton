"""A month, a year or all time as a story to click through, and to save as pictures."""

from datetime import date

from fastapi import APIRouter, HTTPException, Request

from beton.database import Database
from beton.look_back import Period, first_day, tell_story
from beton.routes.today import Month, Year
from beton.templating import render

router = APIRouter(prefix="/look-back")


@router.get("/")
def show_all(request: Request, database: Database):
    return show(request, database, Period(began=first_day(database) or date.today()))


@router.get("/{year}")
def show_year(request: Request, database: Database, year: Year):
    return show(request, database, Period(year))


@router.get("/{year}/{month}")
def show_month(request: Request, database: Database, year: Year, month: Month):
    return show(request, database, Period(year, month))


def show(request: Request, database: Database, period: Period):
    if not period.past_days:
        raise HTTPException(status_code=404)
    screens = tell_story(database, period)
    return render(request, "look_back.html", period=period, screens=screens)
