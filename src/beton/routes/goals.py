"""Goals: a page of what you want to reach, and how far you are."""

import json
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, Request, Response
from sqlalchemy import delete
from sqlmodel import func, select

from beton.database import Database, find, plain
from beton.goals import MEASURES, PERIODS, available_measures, goal_progress, ticks_in_period
from beton.tables import Goal, GoalTick
from beton.templating import render

router = APIRouter()

Period = Literal["week", "month", "year", "once"]


@router.get("")
def goals(request: Request, database: Database):
    return render_goals(request, database, "goals.html")


@router.post("")
def add_goal(
    request: Request,
    database: Database,
    measure: Annotated[str, Form()],
    period: Annotated[Period, Form()],
    target: Annotated[int, Form(ge=1, le=9999)] = 1,
    title: Annotated[str, Form()] = "",
):
    title = title.strip()
    if measure in MEASURES:
        goal = Goal(measure=measure, period=period, target=target)
    elif measure == "own" and title:
        goal = Goal(measure=measure, period=period, title=title)
    else:
        raise HTTPException(status_code=422)
    same = select(Goal).where(Goal.measure == measure, Goal.period == period)
    same = same.where(Goal.target == goal.target, func.plain(Goal.title) == plain(goal.title))
    if database.exec(same).first():  # such as after a double click
        message = json.dumps({"tell": "You already have this goal"})
        return Response(status_code=204, headers={"HX-Trigger": message})
    database.add(goal)
    database.commit()
    return render_goals(request, database, "goal_list.html")


@router.put("/{goal_id}")
def edit_goal(
    request: Request,
    database: Database,
    goal_id: int,
    target: Annotated[int | None, Form(ge=1, le=9999)] = None,
    title: Annotated[str, Form()] = "",
    period: Annotated[Period | None, Form()] = None,
):
    goal = find(database, Goal, goal_id)
    goal.target = target or goal.target
    goal.title = title.strip() or goal.title
    if goal.measure == "own" or period != "once":  # nothing to count has no end
        goal.period = period or goal.period
    database.add(goal)
    database.commit()
    return render_goals(request, database, "goal_list.html")


@router.post("/{goal_id}/done")
def tick_goal(request: Request, database: Database, goal_id: int):
    """Tick or untick a goal for now. What you reached before stays."""
    ticks = ticks_in_period(database, find(database, Goal, goal_id))
    for tick in ticks:
        database.delete(tick)
    if not ticks:
        database.add(GoalTick(goal_id=goal_id, day=date.today()))
    database.commit()
    return render_goals(request, database, "goal_list.html")


@router.delete("/{goal_id}")
def remove_goal(request: Request, database: Database, goal_id: int):
    database.delete(find(database, Goal, goal_id))
    database.exec(delete(GoalTick).where(GoalTick.goal_id == goal_id))
    database.commit()
    return render_goals(request, database, "goal_list.html")


def render_goals(request: Request, database: Database, template: str):
    goals = goal_progress(database)
    reached = sum(goal.percent == 100 for goal in goals)
    words = f"of {len(goals)} {'goal' if len(goals) == 1 else 'goals'} reached"
    return render(
        request,
        template,
        summary=(reached or "0", words) if goals else ("", "No goals yet"),
        goals=goals,
        measures=available_measures(),
        periods=PERIODS,
    )
