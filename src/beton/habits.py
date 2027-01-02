"""Habit streaks, and how the days felt."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

from sqlalchemy import delete, update
from sqlalchemy.orm import InstrumentedAttribute
from sqlmodel import Session, select

from beton.calendar import days_in_week
from beton.preferences import load_preferences
from beton.tables import HabitCheck, Score, Sleep

MAX_LEVEL = 5
WEEKS_BEFORE = 8
USUAL_WEEKS = 4  # what is usual comes from this many weeks before this one


@dataclass(frozen=True)
class Cell:
    """One day in a row of squares."""

    day: date
    level: int
    label: str
    text: str = ""

    @property
    def style(self) -> str:
        return f"level-{self.level}"


@dataclass(frozen=True)
class Row:
    """A habit or a rating in this week, and what is usual for you."""

    name: str
    cells: list[Cell]
    so_far: str
    usually: str


@dataclass(frozen=True)
class EarlierWeek:
    monday: date
    done: int | None  # None is before the habit began

    @property
    def shade(self) -> int:
        return 100 * (self.done or 0) // 7


def days_checked(database: Session, habit: str) -> set[date]:
    return set(database.exec(select(HabitCheck.day).where(HabitCheck.habit == habit)))


def switch_habit(database: Session, habit: str, day: date) -> bool:
    """Tick a habit off, or take the tick away. Returns whether it is ticked now."""
    check = database.get(HabitCheck, (day, habit))
    if check:
        database.delete(check)
    else:
        database.add(HabitCheck(day=day, habit=habit))
    database.commit()
    return not check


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


def names_with_days(database: Session, column: InstrumentedAttribute) -> list[str]:
    """Every habit or rating that has days, also those you removed."""
    return list(database.exec(select(column).distinct()))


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


def this_week() -> list[date]:
    """Monday until today."""
    return [day for day in days_in_week(date.today()) if day <= date.today()]


def weeks_before(done: set[date], number: int) -> list[EarlierWeek]:
    """How often you did a habit in each of the last weeks before this one."""
    weeks, monday = [], this_week()[0]
    for ago in reversed(range(1, number + 1)):
        days = days_in_week(monday - timedelta(weeks=ago))
        began = done and min(done) <= days[-1]
        weeks.append(EarlierWeek(days[0], len(done.intersection(days)) if began else None))
    return weeks


def round_half_up(value: float) -> int:
    """Python rounds 2.5 to 2 and 3.5 to 4, which looks like a mistake."""
    return int(value + 0.5)


def habit_week(habit: str, done: set[date]) -> Row:
    cells = [habit_cell(day, day in done) for day in this_week()]
    before = [week.done for week in weeks_before(done, USUAL_WEEKS) if week.done is not None]
    return Row(
        habit,
        cells,
        so_far=str(len(done.intersection(this_week()))),
        usually=str(round_half_up(mean(before))) if before else "",
    )


def rating_weeks(database: Session) -> list[Row]:
    """What you rate and how long you slept, darker when higher."""
    preferences = load_preferences()
    rows = [
        rating_week(rating, scores_of(database, rating), scored) for rating in preferences.ratings
    ]
    if preferences.sleep:
        rows.append(rating_week("Slept", hours_slept(database), slept))
    return rows


def rating_week(name: str, values: dict[date, float], cell: Callable) -> Row:
    monday = this_week()[0]
    now = [values[day] for day in this_week() if day in values]
    days_before = (monday - timedelta(days=ago) for ago in range(1, 7 * USUAL_WEEKS + 1))
    before = [values[day] for day in days_before if day in values]
    return Row(
        name,
        [cell(day, values.get(day)) for day in this_week()],
        so_far=f"{mean(now):.1f}" if now else "",
        usually=f"{mean(before):.1f}" if before else "",
    )


def habit_cell(day: date, done: float | None) -> Cell:
    return Cell(day, 4 if done else 0, "Done" if done else "Not done")


def scored(day: date, score: int | None) -> Cell:
    return Cell(day, score or 0, f"{score} of 5" if score else "Not rated", str(score or ""))


def slept(day: date, hours: float | None) -> Cell:
    """Nine hours or more is the darkest square, five or less the lightest."""
    if hours is None:
        return Cell(day, 0, "Not filled in")
    level = min(max(round_half_up(hours) - 4, 1), MAX_LEVEL)
    short = f"{round(hours, 1):g}"
    return Cell(day, level, f"{short} hours", short)
