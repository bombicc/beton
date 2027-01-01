"""Goals that fill in from what you record."""

from calendar import monthrange
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlmodel import Session, func, select

from beton.calendar import tasks_by_day
from beton.preferences import load_preferences
from beton.tables import (
    Application,
    Goal,
    GoalTick,
    HabitCheck,
    JournalPage,
    PlanItem,
    Resource,
    Task,
)

PLAN = "Plan items done"
PERIODS = {"week": "every week", "month": "every month", "year": "every year", "once": "once"}


@dataclass(frozen=True)
class Measure:
    """Something that can be counted: rows with a date in the period."""

    name: str
    day: Any
    condition: Any = True
    module: str | None = None


MEASURES = {
    "applications": Measure(
        "Applications sent", Application.applied_on, Application.stage != "Saved", module="jobs"
    ),
    "resources": Measure("Courses and books finished", Resource.finished_on, module="learning"),
    "tasks": Measure("Tasks finished", Task.done_on, module="tasks"),
    "habits": Measure("Habits checked", HabitCheck.day, module="habits"),
    "plan": Measure(PLAN, PlanItem.day, PlanItem.done),
    "journal": Measure(
        "Days written about", JournalPage.day, func.trim(JournalPage.text, " \t\r\n") != ""
    ),
}


@dataclass(frozen=True)
class Progress:
    goal: Goal
    title: str
    count: int
    measured: bool

    @property
    def percent(self) -> int:
        return min(100, 100 * self.count // self.goal.target)


def available_measures() -> dict[str, Measure]:
    """Leave out what belongs to modules that are switched off."""
    disabled = load_preferences().disabled_modules
    return {key: measure for key, measure in MEASURES.items() if measure.module not in disabled}


def period_dates(period: str, day: date) -> tuple[date, date]:
    """The first and last day of the week, month or year that a day is in. "Once" has no limits."""
    if period == "once":
        return date.min, date.max
    if period == "week":
        monday = day - timedelta(days=day.weekday())
        return monday, monday + timedelta(days=6)
    if period == "month":
        return day.replace(day=1), day.replace(day=monthrange(day.year, day.month)[1])
    return date(day.year, 1, 1), date(day.year, 12, 31)


def count_days(
    database: Session, measure: Measure, first: date = date.min, last: date = date.max
) -> Counter[date]:
    """How many there were on each day."""
    in_period = select(measure.day, func.count()).where(
        measure.day.between(first, last), measure.condition
    )
    counts = Counter(dict(database.exec(in_period.group_by(measure.day)).all()))
    if measure.name == PLAN:  # a day also counts the tasks you did without planning them
        for day, tasks in tasks_by_day(database, first, last).items():
            counts[day] += sum(task.done_on == day for task in tasks)
    return counts


def goal_progress(database: Session) -> list[Progress]:
    measures = available_measures()
    progress = []
    for goal in database.exec(select(Goal).order_by(Goal.id)):
        first, last = period_dates(goal.period, date.today())
        if goal.measure in measures:
            measure = measures[goal.measure]
            done = count_days(database, measure, first, last).total()
            progress.append(Progress(goal, measure.name, done, measured=True))
        elif goal.measure == "own":
            done = bool(ticks_in_period(database, goal))
            progress.append(Progress(goal, goal.title, int(done), measured=False))
    return progress


def ticks_in_period(database: Session, goal: Goal) -> list[GoalTick]:
    """When you ticked a goal of your own in this week, month or year."""
    in_period = GoalTick.day.between(*period_dates(goal.period, date.today()))
    return database.exec(select(GoalTick).where(GoalTick.goal_id == goal.id, in_period)).all()


def times_reached(database: Session, first: date, last: date) -> int:
    """How often you reached a goal between two days. A weekly one counts again each week."""
    days = list(database.exec(select(GoalTick.day)))
    measures = available_measures()
    for goal in database.exec(select(Goal).where(Goal.measure.in_(measures))).all():
        days += days_reached(database, goal, measures[goal.measure])
    return sum(first <= day <= last for day in days)


def days_reached(database: Session, goal: Goal, measure: Measure) -> list[date]:
    """The days a goal was full, or the day you set it if there was enough already."""
    counts, reached = Counter(), []
    for day, number in sorted(count_days(database, measure).items()):
        _first, end = period_dates(goal.period, day)
        before, counts[end] = counts[end], counts[end] + number
        if before < goal.target <= counts[end] and end >= goal.since:
            reached.append(max(day, goal.since))
    return reached
