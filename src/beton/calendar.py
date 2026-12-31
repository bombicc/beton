"""Turn saved days into the squares of the calendar."""

import calendar
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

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
            done.get(day, 0) + sum(1 for task in tasks[day] if task.done_on),
            habits.get(day, 0),
        )
        for day in days
    ]


def tasks_by_day(database: Session, first: date, last: date) -> dict[date, list[Task]]:
    """Tasks that belong to a day without being in its plan.

    That is the day you finished it. An open one belongs to the day it was due, and to today.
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
        if item and (item.done or item.day >= today):
            continue  # it is in a plan
        days = {task.done_on} if task.done_on else {task.due, today}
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


def get_days(database: Session, days: Iterable[date]) -> list[tuple[Square, list[PlanItem]]]:
    """Squares together with what is planned on them."""
    squares = get_squares(database, sorted(days))
    return [(square, planned_items(database, square.day)) for square in squares]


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


CLOCK = r"((?:[01]?\d|2[0-3])[:.][0-5]\d(?:\s*[ap]m)?|(?:1[0-2]|0?[1-9])\s*[ap]m)"
PLAN_TEXT = re.compile(
    rf"^(?:(?:at\s+)?{CLOCK}(?:\s*(?:[-–]|to)\s*{CLOCK})?,?\s+)?(.+)$",  # noqa: RUF001
    re.IGNORECASE,
)
TIME_LAST = re.compile(
    rf"^(.+?),?\s+(?:at\s+)?({CLOCK}(?:\s*(?:[-–]|to)\s*{CLOCK})?)$",  # noqa: RUF001
    re.IGNORECASE,
)
SHARED_HALF = re.compile(
    r"\b(\d{1,2})([:.]\d\d)?(?=\s*(?:[-–]|to)\s*(\d{1,2})([:.]\d\d)?\s*([ap]m)\b)",  # noqa: RUF001
    re.IGNORECASE,
)


def read_plan(text: str, day: date) -> PlanItem | None:
    """Read text such as "Gym", "18:00 Gym", "6-7pm Gym", "18:00-19:30 Gym" or "Gym at 6pm"."""
    text = write_both_halves(text.strip())
    match = PLAN_TEXT.match(text)
    if match and not match[1]:
        match = PLAN_TEXT.match(TIME_LAST.sub(r"\2 \1", text))
    if not match:
        return None
    start, end, title = match.groups()
    return PlanItem(
        day=day,
        title=title,
        start=read_clock(start) if start else None,
        end=read_clock(end) if end else None,
    )


def write_both_halves(text: str) -> str:
    """Turn "6-7pm" into "6pm-7pm"."""

    def add_half(match: re.Match) -> str:
        first, second = (int(match[1]), match[2] or ""), (int(match[3]), match[4] or "")
        return match[0] + match[5] if first < second else match[0]

    return SHARED_HALF.sub(add_half, text, count=1)


def read_clock(text: str) -> time:
    """Read "18:00", "6pm" or "6:30 pm"."""
    hour, minute, *_ = [int(number) for number in re.findall(r"\d+", text)] + [0]
    if text.lower().endswith("am"):
        hour %= 12
    elif text.lower().endswith("pm"):
        hour = hour % 12 + 12
    return time(hour, minute)


def write_clock(moment: time | datetime) -> str:
    """Write "18:00", or "6pm" if you prefer that. Both can be read again."""
    if load_preferences().clock == "24":
        return f"{moment:%H:%M}"
    half = "pm" if moment.hour >= 12 else "am"
    return f"{moment.hour % 12 or 12}{f':{moment:%M}' if moment.minute else ''}{half}"
