"""Charts of what you recorded."""

from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Request

from beton import insights
from beton.database import Database, is_unused
from beton.look_back import covers, days_to_go
from beton.tables import PlanItem
from beton.templating import render
from beton.trends import get_trends, some_dates

router = APIRouter(prefix="/insights")

Span = Literal["month", "quarter", "year"]


@router.get("")
def show_insights(request: Request, database: Database, span: Span = "month", picked: str = ""):
    plans = insights.plan_per_day(database)
    weeks = insights.by_week(plans)
    jobs, reply_days = insights.job_results(database)
    followed = insights.plan_followed(database)
    summary = (f"{followed}%", "of your plan done in the last 30 days")
    return render(
        request,
        "insights.html",
        summary=summary if followed is not None else ("", "Nothing planned before today yet"),
        has_finished=any(week.done for week in weeks),
        weeks=weeks,
        plan_is_unused=is_unused(database, PlanItem),
        weekdays=insights.by_weekday(plans),
        jobs=jobs,
        reply_days=reply_days,
        comparisons=insights.what_goes_together(database),
        covers=covers(database),
        days_to_go=days_to_go(database),
        **trends_of(database, span, picked),
    )


@router.get("/trends/{span}")
def show_trends(request: Request, database: Database, span: Span, picked: str = ""):
    """Another graph. The page's address remembers it, so going back shows the same one."""
    response = render(request, "trends.html", **trends_of(database, span, picked))
    address = urlencode({"span": span, "picked": picked})
    response.headers["HX-Replace-Url"] = f"/insights?{address}"
    return response


def trends_of(database: Database, span: str, picked: str = "") -> dict:
    """The small graphs, and the one that is shown large. That is the first until you pick one."""
    trends = get_trends(database, span)
    large = [trend for trend in trends if trend.id == picked] or trends or [None]
    return {"span": span, "trends": trends, "large": large[0], "dates": some_dates(span)}
