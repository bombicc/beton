"""Habit streaks, and how the days felt."""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import delete, update
from sqlalchemy.orm import InstrumentedAttribute
from sqlmodel import Session, select

from beton.preferences import load_preferences
from beton.tables import HabitCheck, Score, Sleep

DAYS_SHOWN = 30
MAX_LEVEL = 5


@dataclass(frozen=True)
class Cell:
    """One day in a row of squares."""

    day: date
    level: int
    label: str


def recent_days() -> list[date]:
    return [date.today() - timedelta(days=ago) for ago in reversed(range(DAYS_SHOWN))]


def days_checked(database: Session, habit: str) -> set[date]:
    return set(database.exec(select(HabitCheck.day).where(HabitCheck.habit == habit)))


def done_or_not(done: set[date]) -> dict[date, int]:
    """1 or 0 for each day since the habit began. Today only counts once it is done."""
    if not done:
        return {}
    first = min(done)
    days = [first + timedelta(days=number) for number in range((date.today() - first).days)]
    return {day: int(day in done) for day in days} | dict.fromkeys(done, 1)


def scores_of(database: Session, rating: str) -> dict[date, int]:
    scores = select(Score.day, Score.score).where(Score.rating == rating, Score.score.is_not(None))
    return dict(database.exec(scores).all())


def hours_slept(database: Session) -> dict[date, float]:
    return dict(database.exec(select(Sleep.day, Sleep.hours).where(Sleep.hours.is_not(None))).all())


def rename(database: Session, column: InstrumentedAttribute, old: str, new: str) -> None:
    """Give the days of a habit or rating its new name. A day that had both keeps one."""
    renamed = update(column.class_).where(column == old).values({column: new})
    database.exec(renamed.prefix_with("OR IGNORE"))
    database.exec(delete(column.class_).where(column == old))
    database.commit()


def count_streak(days: set[date]) -> int:
    """Days in a row up to now. Today only counts once it is checked."""
    day = date.today()
    if day not in days:
        day -= timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def habit_row(days: set[date]) -> list[Cell]:
    return [
        Cell(day, 4 if day in days else 0, "Done" if day in days else "Not done")
        for day in recent_days()
    ]


def rating_rows(database: Session) -> list[tuple[str, list[Cell]]]:
    """What you rate and how long you slept, darker when higher."""
    preferences, rows = load_preferences(), []
    for rating in preferences.ratings:
        scores = scores_of(database, rating)
        rows.append((rating, [scored(day, scores.get(day)) for day in recent_days()]))
    if preferences.sleep:
        hours = hours_slept(database)
        rows.append(("Slept", [slept(day, hours.get(day)) for day in recent_days()]))
    return rows


def scored(day: date, score: int | None) -> Cell:
    return Cell(day, score or 0, f"{score} of 5" if score else "Not rated")


def slept(day: date, hours: float | None) -> Cell:
    """Nine hours or more is the darkest square, five or less the lightest."""
    if hours is None:
        return Cell(day, 0, "Not rated")
    return Cell(day, min(max(round(hours) - 4, 1), MAX_LEVEL), f"{hours:g} hours")
