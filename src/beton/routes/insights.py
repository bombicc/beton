"""Pictures of what you recorded."""

from datetime import date
from statistics import mean

from fastapi import APIRouter, Request

from beton import insights
from beton.calendar import get_squares
from beton.database import Database
from beton.look_back import covers, days_to_go
from beton.preferences import load_preferences
from beton.templating import render
from beton.your_year import LATELY, Year, example_year, get_years, month_columns

router = APIRouter(prefix="/insights")

MOST_COMPARISONS = 6


@router.get("")
def show_insights(request: Request, database: Database, show: str = ""):
    """The page's address remembers what you picked, so going back shows it again."""
    jobs, reply_days = insights.job_results(database)
    years = get_years(database)
    return render(
        request,
        "insights.html",
        summary=summarise(years, get_squares(database, [date.today()])[0].planned),
        years=years,
        year=next((year for year in years if year.id == show), years[0] if years else None),
        example=example_year(),
        months=month_columns(),
        jobs=jobs,
        reply_days=reply_days,
        comparisons=compare(insights.what_goes_together(database)),
        enough_sleep=insights.enough_sleep(load_preferences().good_sleep),
        covers=covers(database),
        days_to_go=days_to_go(database),
    )


def summarise(years: list[Year], planned_today: int) -> tuple[str, str]:
    lately = years[0].last_weeks if years and years[0].id == "plan" else []
    if not lately:
        return "", "Today counts once it is over" if planned_today else "Nothing planned lately"
    if not years[0].has_average:
        number, *words = years[0].so_far.split()
        return number, " ".join([words[0], "with a plan", *words[1:]])
    return years[0].scale.write(mean(lately)), f"of your plan done in the last {LATELY} weeks"


def compare(groups: dict[str, dict[str, insights.Difference]]) -> list[tuple]:
    """The biggest differences, such as ("Exercise", "Mood", 3.8 and 2.7)."""
    found = [
        (habit, rating, difference)
        for habit, ratings in groups.items()
        for rating, difference in ratings.items()
    ]
    return sorted(found, key=lambda each: -abs(each[2].change))[:MOST_COMPARISONS]
