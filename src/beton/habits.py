"""Habit streaks, and how the days felt."""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import delete, update
from sqlmodel import Session, select

from beton.preferences import load_preferences
from beton.tables import DayRating, HabitCheck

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


def rename_habit(database: Session, old: str, new: str) -> None:
    """Give a habit's days its new name. A day that had both keeps one."""
    renamed = update(HabitCheck).where(HabitCheck.habit == old).values(habit=new)
    database.exec(renamed.prefix_with("OR IGNORE"))
    database.exec(delete(HabitCheck).where(HabitCheck.habit == old))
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


def rating_rows(database: Session) -> dict[str, list[Cell]]:
    """The ratings you use, darker when higher."""
    recent = select(DayRating).where(DayRating.day >= recent_days()[0])
    ratings = {rating.day: rating for rating in database.exec(recent)}
    return {
        "Slept" if name == "sleep" else name.capitalize(): [
            (slept if name == "sleep" else scored)(day, getattr(ratings.get(day), name, None))
            for day in recent_days()
        ]
        for name in load_preferences().ratings
    }


def scored(day: date, score: int | None) -> Cell:
    return Cell(day, score or 0, f"{score} of 5" if score else "Not rated")


def slept(day: date, hours: float | None) -> Cell:
    """Nine hours or more is the darkest square, five or less the lightest."""
    if hours is None:
        return Cell(day, 0, "Not rated")
    return Cell(day, min(max(round(hours) - 4, 1), MAX_LEVEL), f"{hours:g} hours")
