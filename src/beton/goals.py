"""Goals that fill in from what you record."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlmodel import Session, func, select

from beton.preferences import load_preferences
from beton.tables import Application, Goal, HabitCheck, JournalPage, PlanItem, Resource, Task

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
    "plan": Measure("Plan items done", PlanItem.day, PlanItem.done),
    "journal": Measure("Days written about", JournalPage.day, JournalPage.text != ""),
}


@dataclass(frozen=True)
class Progress:
    goal: Goal
    title: str
    count: int
    measured: bool

    @property
    def percent(self) -> int:
        return min(100, round(100 * self.count / self.goal.target))


def available_measures() -> dict[str, Measure]:
    """Leave out what belongs to modules that are switched off."""
    disabled = load_preferences().disabled_modules
    return {key: measure for key, measure in MEASURES.items() if measure.module not in disabled}


def period_dates(period: str) -> tuple[date, date]:
    """The first and last day of this week, month or year. "Once" has no limits."""
    today = date.today()
    if period == "once":
        return date.min, date.max
    if period == "week":
        monday = today - timedelta(days=today.weekday())
        return monday, monday + timedelta(days=6)
    if period == "month":
        return today.replace(day=1), today.replace(day=monthrange(today.year, today.month)[1])
    return date(today.year, 1, 1), date(today.year, 12, 31)


def count(database: Session, measure: Measure, first: date, last: date) -> int:
    in_period = select(func.count()).where(measure.day.between(first, last), measure.condition)
    return database.exec(in_period).one()


def goal_progress(database: Session) -> list[Progress]:
    measures = available_measures()
    progress = []
    for goal in database.exec(select(Goal).order_by(Goal.id)):
        first, last = period_dates(goal.period)
        if goal.measure in measures:
            measure = measures[goal.measure]
            done = count(database, measure, first, last)
            progress.append(Progress(goal, measure.name, done, measured=True))
        elif goal.measure == "own":
            done = goal.done_on is not None and first <= goal.done_on <= last
            progress.append(Progress(goal, goal.title, int(done), measured=False))
    return progress
