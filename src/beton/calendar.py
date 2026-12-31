"""Turn saved days into the squares of the calendar."""

import calendar
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func
from sqlmodel import Session, select

from beton.preferences import load_preferences
from beton.tables import HabitCheck, PlanItem, Task

LIGHTEST = 15  # percent of your colour, for a day with only habits


@dataclass(frozen=True)
class Square:
    """One day on the calendar."""

    day: date
    planned: int = 0
    done: int = 0
    habits: int = 0

    @property
    def shade(self) -> int:
        """How much of the plan is done, in percent. Habits only keep a day from being grey."""
        if self.done:
            return max(100 * self.done // self.planned, LIGHTEST)
        return LIGHTEST if self.habits else 0

    @property
    def style(self) -> str:
        """Today stays black until you tick the first thing off."""
        styles = {
            "today": self.day == date.today(),
            "ahead": self.day > date.today(),
            "shade": self.day < date.today() or (self.day == date.today() and self.shade),
            "deep": self.shade >= 80,
            "whole": self.shade == 100,
        }
        return " ".join(name for name, fits in styles.items() if fits)

    @property
    def label(self) -> str:
        if not self.planned:
            return ""
        if self.day > date.today():
            return f"{self.planned} planned"
        return f"{self.done} of {self.planned} done"

    @property
    def ticked_off(self) -> int:
        """Everything you did, for looking back."""
        return self.done + self.habits

    @property
    def column(self) -> int:
        return self.day.weekday()

    @property
    def row(self) -> int:
        return (self.day.day - 1 + self.day.replace(day=1).weekday()) // 7


def get_squares(database: Session, days: Iterable[date]) -> list[Square]:
    days = list(days)

    def count_by_day(day, *only) -> dict[date, int]:
        in_range = day.between(days[0], days[-1])
        counts = select(day, func.count()).where(in_range, *only).group_by(day)
        return dict(database.exec(counts).all())

    planned = count_by_day(PlanItem.day)
    done = count_by_day(PlanItem.day, PlanItem.done)
    habits = count_by_day(HabitCheck.day)
    tasks = tasks_by_day(database, days[0], days[-1])
    return [
        Square(
            day,
            planned.get(day, 0) + len(tasks[day]),
            done.get(day, 0) + sum(1 for task in tasks[day] if task.done_on == day),
            habits.get(day, 0),
        )
        for day in days
    ]


def tasks_by_day(database: Session, first: date, last: date) -> dict[date, list[Task]]:
    """Tasks that belong to a day without being in its plan.

    That is the day you finished it, or today while it is open. If you didn't finish it by the
    day it was due, it stays open there, so that day keeps its colour.
    """
    tasks, today = defaultdict(list), date.today()
    if "tasks" in load_preferences().disabled_modules:
        return tasks
    rows = database.exec(
        select(Task, PlanItem)
        .join(PlanItem, PlanItem.id == Task.plan_id, isouter=True)
        .where(Task.done_on.is_not(None) | (Task.due <= today))
        .order_by(Task.due.is_(None), Task.due, Task.id)
    )
    for task, item in rows:
        last = task.done_on or today
        is_planned = item and (item.done or item.day >= today)
        days = set() if is_planned else {last}
        if task.due and task.due < last:
            days.add(task.due)
        for day in days - {item.day if item else None}:
            if first <= day <= last:
                tasks[day].append(task)
    return tasks


def planned_items(database: Session, day: date) -> list[PlanItem]:
    """A day's plan in the order of the clock, then what has no time."""
    return database.exec(
        select(PlanItem)
        .where(PlanItem.day == day)
        .order_by(PlanItem.start.is_(None), PlanItem.start, PlanItem.id)
    ).all()


def get_days(
    database: Session, days: Iterable[date]
) -> list[tuple[Square, list[PlanItem], list[Task]]]:
    """Squares together with what is planned on them, and the tasks that count there too."""
    squares = get_squares(database, sorted(days))
    tasks = tasks_by_day(database, squares[0].day, squares[-1].day)
    return [(each, planned_items(database, each.day), tasks[each.day]) for each in squares]


def days_in_week(day: date) -> list[date]:
    """Monday to Sunday of the week that a day is in."""
    monday = day - timedelta(days=day.weekday())
    return [monday + timedelta(days=number) for number in range(7)]


def days_in_month(year: int, month: int) -> list[date]:
    length = calendar.monthrange(year, month)[1]
    return [date(year, month, number) for number in range(1, length + 1)]


def today_or_first(days: list[date]) -> date:
    """Where another view of the calendar continues."""
    return date.today() if date.today() in days else days[0]
