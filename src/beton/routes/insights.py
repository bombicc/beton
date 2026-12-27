"""Goals, and charts of what you recorded."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, Request
from sqlmodel import select

from beton import insights
from beton.database import Database, find
from beton.goals import MEASURES, PERIODS, available_measures, goal_progress, period_dates
from beton.tables import Goal, PlanItem
from beton.templating import render

router = APIRouter(prefix="/insights")


@router.get("")
def show_insights(request: Request, database: Database):
    finished = insights.finished_per_day(database)
    jobs, reply_days = insights.job_results(database)
    return render(
        request,
        "insights.html",
        goals=goal_progress(database),
        measures=available_measures(),
        periods=PERIODS,
        has_plans=database.exec(select(PlanItem.id)).first() is not None,
        weeks=insights.by_week(finished),
        weekdays=insights.by_weekday(finished),
        followed=insights.plan_followed(database),
        jobs=jobs,
        reply_days=reply_days,
        comparisons=insights.what_goes_with_mood(database),
    )


@router.post("/goals")
def add_goal(
    request: Request,
    database: Database,
    measure: Annotated[str, Form()],
    period: Annotated[Literal["week", "month", "year"], Form()],
    target: Annotated[int, Form(ge=1, le=9999)] = 1,
    title: Annotated[str, Form()] = "",
):
    title = title.strip()
    if measure in MEASURES:
        database.add(Goal(measure=measure, period=period, target=target))
    elif measure == "own" and title:
        database.add(Goal(measure=measure, period=period, title=title))
    else:
        raise HTTPException(status_code=422)
    database.commit()
    return show_goals(request, database)


@router.post("/goals/{goal_id}/done")
def tick_goal(request: Request, database: Database, goal_id: int):
    goal = find(database, Goal, goal_id)
    first, _last = period_dates(goal.period)
    done = goal.done_on is not None and goal.done_on >= first
    goal.done_on = None if done else date.today()
    database.add(goal)
    database.commit()
    return show_goals(request, database)


@router.delete("/goals/{goal_id}")
def remove_goal(request: Request, database: Database, goal_id: int):
    database.delete(find(database, Goal, goal_id))
    database.commit()
    return show_goals(request, database)


def show_goals(request: Request, database: Database):
    return render(request, "goals.html", goals=goal_progress(database))
