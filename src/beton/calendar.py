"""Turn saved days into the squares of the calendar."""

import calendar
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, time

from sqlalchemy import func
from sqlmodel import Session, select

from beton.tables import PlanItem

BUSIEST_LEVEL = 5


@dataclass(frozen=True)
class Square:
    """One day on the calendar."""

    day: date
    planned: int = 0
    done: int = 0

    @property
    def style(self) -> str:
        """Today and coming days look special. Past days get bluer the more was done."""
        if self.day == date.today():
            return "today"
        if self.day > date.today():
            return "ahead"
        return f"level-{min(self.done, BUSIEST_LEVEL)}"

    @property
    def label(self) -> str:
        if not self.planned:
            return ""
        if self.day > date.today():
            return f"{self.planned} planned"
        return f"{self.done} of {self.planned} done"

    @property
    def column(self) -> int:
        return self.day.weekday()

    @property
    def row(self) -> int:
        return (self.day.day - 1 + self.day.replace(day=1).weekday()) // 7


def get_squares(database: Session, days: Iterable[date]) -> list[Square]:
    days = list(days)
    counts = database.exec(
        select(PlanItem.day, func.count(), func.count().filter(PlanItem.done))
        .where(PlanItem.day >= days[0], PlanItem.day <= days[-1])
        .group_by(PlanItem.day)
    )
    saved = {day: Square(day, planned, done) for day, planned, done in counts}
    return [saved.get(day, Square(day)) for day in days]


def days_in_month(year: int, month: int) -> list[date]:
    length = calendar.monthrange(year, month)[1]
    return [date(year, month, number) for number in range(1, length + 1)]


CLOCK = r"((?:[01]?\d|2[0-3])[:.][0-5]\d(?:\s*[ap]m)?|(?:1[0-2]|0?[1-9])\s*[ap]m)"
PLAN_TEXT = re.compile(
    rf"^(?:{CLOCK}(?:\s*(?:[-–]|to)\s*{CLOCK})?,?\s+)?(.+)$",  # noqa: RUF001
    re.IGNORECASE,
)


def read_plan(text: str, day: date) -> PlanItem | None:
    """Read text such as "Gym", "18:00 Gym", "6pm Gym" or "18:00-19:30 Gym"."""
    match = PLAN_TEXT.match(text.strip())
    if not match:
        return None
    start, end, title = match.groups()
    return PlanItem(
        day=day,
        title=title,
        start=read_clock(start) if start else None,
        end=read_clock(end) if end else None,
    )


def read_clock(text: str) -> time:
    """Read "18:00", "6pm" or "6:30 pm"."""
    hour, minute, *_ = [int(number) for number in re.findall(r"\d+", text)] + [0]
    if text.lower().endswith("am"):
        hour %= 12
    elif text.lower().endswith("pm"):
        hour = hour % 12 + 12
    return time(hour, minute)
