"""Charts of what you recorded."""

from typing import Literal

from fastapi import APIRouter, Request

from beton import insights
from beton.database import Database, is_unused
from beton.tables import PlanItem
from beton.templating import render
from beton.trends import first_day, get_trends

router = APIRouter(prefix="/insights")


@router.get("")
def show_insights(request: Request, database: Database):
    plans = insights.plan_per_day(database)
    weeks = insights.by_week(plans)
    jobs, reply_days = insights.job_results(database)
    followed = insights.plan_followed(database)
    summary = (f"{followed}%", "of your plan done in the last 30 days")
    return render(
        request,
        "insights.html",
        summary=summary if followed is not None else ("", "No planned days to look back on"),
        has_finished=any(week.done for week in weeks),
        weeks=weeks,
        plan_is_unused=is_unused(database, PlanItem),
        weekdays=insights.by_weekday(plans),
        jobs=jobs,
        reply_days=reply_days,
        comparisons=insights.what_goes_with_mood(database),
        **trends_of(database, "month"),
    )


@router.get("/trends/{span}")
def show_trends(request: Request, database: Database, span: Literal["month", "quarter", "year"]):
    return render(request, "trends.html", **trends_of(database, span))


def trends_of(database: Database, span: str) -> dict:
    return {"span": span, "first_day": first_day(span), "trends": get_trends(database, span)}
