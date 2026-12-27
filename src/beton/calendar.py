"""Turn saved days into the squares of the calendar."""

import calendar
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, time

from sqlalchemy import func
from sqlmodel import Session, select

from beton.database import PlanItem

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


CLOCK = r"([01]?\d|2[0-3])[:.]([0-5]\d)"
PLAN_TEXT = re.compile(rf"^(?:{CLOCK}(?:\s*[-–]\s*{CLOCK})?\s+)?(.+)$")  # noqa: RUF001


def read_plan(text: str, day: date) -> PlanItem | None:
    """Read text such as "Gym", "18:00 Gym" or "18:00-19:30 Gym"."""
    match = PLAN_TEXT.match(text.strip())
    if not match:
        return None
    start_hour, start_minute, end_hour, end_minute, title = match.groups()
    return PlanItem(
        day=day,
        title=title,
        start=time(int(start_hour), int(start_minute)) if start_hour else None,
        end=time(int(end_hour), int(end_minute)) if end_hour else None,
    )
