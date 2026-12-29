"""Look back on a month or a year: one screen for each thing worth telling.

Every number comes from the journal. A screen without enough behind it is left out.
The screens only say what happened. How they look is in look_back.js.
"""

from calendar import day_name, month_name
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean
from typing import Any

from sqlmodel import Session, func, select

from beton.calendar import Square, days_in_month, get_squares
from beton.files import get_pictures
from beton.habits import days_checked, hours_slept, scores_of
from beton.insights import job_results, what_goes_together
from beton.preferences import load_preferences
from beton.tables import Goal, JournalPage, Resource, Task

ENOUGH_DAYS = 7  # with something done, a rating or sleep, to say something about them
ENOUGH_WORDS = 50
SHORTEST_STREAK = 3
SMALLEST_FULL_DAY = 3  # things done
MOST_ROWS = 5  # that fit on a screen

Screen = dict[str, Any]


@dataclass(frozen=True)
class Period:
    """A month, or a whole year."""

    year: int
    month: int | None = None

    @property
    def title(self) -> str:
        return month_name[self.month] if self.month else str(self.year)

    @property
    def path(self) -> str:
        return f"/look-back/{self.year}" + (f"/{self.month}" if self.month else "")

    @property
    def days(self) -> list[date]:
        months = [self.month] if self.month else range(1, 13)
        return [day for month in months for day in days_in_month(self.year, month)]

    @property
    def past_days(self) -> list[date]:
        return [day for day in self.days if day <= date.today()]


def recent_periods() -> list[Period]:
    """This month and year, and the ones before."""
    today = date.today()
    last_month = today.replace(day=1) - timedelta(days=1)
    return [
        Period(today.year, today.month),
        Period(last_month.year, last_month.month),
        Period(today.year),
        Period(today.year - 1),
    ]


def has_story(database: Session, period: Period) -> bool:
    days = period.past_days
    return bool(days) and any(square.done for square in get_squares(database, days))


def tell_story(database: Session, period: Period) -> list[Screen]:
    """The screens in order. Empty when nothing was done yet."""
    days = period.past_days
    squares = get_squares(database, days) if days else []
    if not any(square.done for square in squares):
        return []
    disabled = load_preferences().disabled_modules
    screens = [
        {"kind": "opening"},
        days_with_something(squares),
        things_done(squares, period),
        best_weekday(squares),
        fullest_day(squares),
        longest_streak(squares),
    ]
    if "habits" not in disabled:
        screens += [habits(database, days)]
    screens += [words(database, days, period)]
    if "habits" not in disabled:
        screens += [
            ratings(database, days, period),
            sleep(database, days, period),
            together(database, days),
        ]
    if "jobs" not in disabled:
        screens += [jobs(database, days)]
    screens += [also(database, days, disabled), None if period.month else fullest_month(squares)]
    return [screen for screen in screens if screen] + [wall(squares, period)]


def days_with_something(squares: list[Square]) -> Screen:
    return {"kind": "days", "count": sum(1 for each in squares if each.done), "of": len(squares)}


def things_done(squares: list[Square], period: Period) -> Screen:
    bars = [
        {"label": label, "value": sum(square.done for square in squares if square.day in days)}
        for label, days in parts(period)
    ]
    return {"kind": "done", "count": sum(square.done for square in squares), "bars": bars}


def best_weekday(squares: list[Square]) -> Screen | None:
    """The day of the week on which you do most, if one stands out."""
    if sum(1 for square in squares if square.done) < ENOUGH_DAYS:
        return None
    averages = [
        round(mean(square.done for square in squares if square.day.weekday() == number), 1)
        for number in range(7)
    ]
    if averages.count(max(averages)) > 1:
        return None
    best = averages.index(max(averages))
    return {"kind": "weekday", "name": day_name[best], "names": list(day_name), "values": averages}


def fullest_day(squares: list[Square]) -> Screen | None:
    fullest = max(squares, key=lambda square: square.done)
    if fullest.done < SMALLEST_FULL_DAY:
        return None
    weekday = day_name[fullest.day.weekday()]
    return {"kind": "day", "count": fullest.done, "weekday": weekday, "date": write(fullest.day)}


def longest_streak(squares: list[Square]) -> Screen | None:
    """The most days in a row with something done."""
    longest, current = [], []
    for square in squares:
        current = [*current, square.day] if square.done else []
        longest = max(longest, current, key=len)
    if len(longest) < SHORTEST_STREAK:
        return None
    return {
        "kind": "streak",
        "count": len(longest),
        "first": write(longest[0]),
        "last": write(longest[-1]),
    }


def habits(database: Session, days: list[date]) -> Screen | None:
    """On which days you did each habit, the most frequent first."""
    rows = []
    for habit in load_preferences().habits:
        checked = days_checked(database, habit)
        rows.append({"name": habit, "days": [int(day in checked) for day in days]})
    rows = [row | {"count": sum(row["days"])} for row in rows if any(row["days"])]
    rows.sort(key=lambda row: row["count"], reverse=True)
    return {"kind": "habits", "rows": rows[:MOST_ROWS]} if rows else None


def words(database: Session, days: list[date], period: Period) -> Screen | None:
    """How much you wrote in your journal. Only the count, never the words."""
    pages = select(JournalPage).where(JournalPage.day.between(days[0], days[-1]))
    counts = {page.day: len(page.text.split()) for page in database.exec(pages)}
    if sum(counts.values()) < ENOUGH_WORDS:
        return None
    return {
        "kind": "words",
        "count": sum(counts.values()),
        "days": sum(1 for count in counts.values() if count),
        "lines": [sum(counts.get(day, 0) for day in days) for days in steps(period)],
    }


def ratings(database: Session, days: list[date], period: Period) -> Screen | None:
    """How each of your ratings went up and down."""
    rows = []
    for rating in load_preferences().ratings:
        scores = only_in(scores_of(database, rating), days)
        if len(scores) >= ENOUGH_DAYS:
            curve = averages_of(scores, period, reach=2)
            average = round(mean(scores.values()), 1)
            rows.append({"name": rating, "average": average, "curve": curve})
    return {"kind": "ratings", "rows": rows[:MOST_ROWS]} if rows else None


def sleep(database: Session, days: list[date], period: Period) -> Screen | None:
    preferences = load_preferences()
    slept = only_in(hours_slept(database), days)
    if not preferences.sleep or len(slept) < ENOUGH_DAYS:
        return None
    return {
        "kind": "sleep",
        "average": round(mean(slept.values()), 1),
        "good": sum(1 for hours in slept.values() if hours >= preferences.good_sleep),
        "enough": preferences.good_sleep,
        "nights": len(slept),
        "bars": averages_of(slept, period),
    }


def together(database: Session, days: list[date]) -> Screen | None:
    """What went with your best days: the biggest rise of a rating."""
    found = [
        (difference.change, group, rating, difference)
        for group, differences in what_goes_together(database, days[0], days[-1]).items()
        for rating, difference in differences.items()
        if difference.change > 0
    ]
    if not found:
        return None
    _change, group, rating, best = max(found, key=lambda each: each[0])
    return {
        "kind": "together",
        "group": group,
        "rating": rating,
        "with": best.with_it,
        "without": best.without,
    }


def jobs(database: Session, days: list[date]) -> Screen | None:
    bars, _reply_days = job_results(database, days[0], days[-1])
    rows = [{"name": bar.label, "count": bar.value} for bar in bars if bar.value]
    return {"kind": "jobs", "rows": rows} if rows else None


def also(database: Session, days: list[date], disabled: set[str]) -> Screen | None:
    """What is only a number, together on one screen."""

    def count(column: Any) -> int:
        return database.exec(select(func.count()).where(column.between(days[0], days[-1]))).one()

    pictures = [each for each in get_pictures(database) if days[0] <= each.day <= days[-1]]
    counts = {
        ("task finished", "tasks finished"): "tasks" not in disabled and count(Task.done_on),
        ("photo", "photos"): len(pictures),
        ("course or book finished", "courses and books finished"): "learning" not in disabled
        and count(Resource.finished_on),
        ("goal reached", "goals reached"): "goals" not in disabled and count(Goal.done_on),
    }
    rows = [
        {"name": one if number == 1 else more, "count": number}
        for (one, more), number in counts.items()
        if number
    ]
    return {"kind": "also", "rows": rows} if len(rows) > 1 else None


def fullest_month(squares: list[Square]) -> Screen | None:
    done = Counter()
    for square in squares:
        done[square.day.month] += square.done
    if sum(1 for count in done.values() if count) < 2:
        return None
    [(month, count)] = done.most_common(1)
    period = Period(squares[0].day.year, month)
    in_month = [square for square in squares if square.day.month == month]
    return wall(in_month, period) | {"kind": "month", "name": period.title, "count": count}


def wall(squares: list[Square], period: Period) -> Screen:
    """The shade of every day. Days that are still to come have none."""
    levels = [square.level for square in squares]
    return {
        "kind": "wall",
        "count": sum(1 for square in squares if square.done),
        "levels": levels + [None] * (len(period.days) - len(levels)),
        "weekday": period.days[0].weekday(),
    }


def parts(period: Period) -> list[tuple[str, set[date]]]:
    """The months of a year, or the days of a month."""
    if period.month:
        return [(str(day.day), {day}) for day in period.days]
    months = range(1, 13)
    return [(month_name[month], set(days_in_month(period.year, month))) for month in months]


def steps(period: Period) -> list[list[date]]:
    """The weeks of a year, or the days of a month, for charts with many points."""
    size = 1 if period.month else 7
    return [period.days[start : start + size] for start in range(0, len(period.days), size)]


def averages_of(values: dict[date, float], period: Period, reach: int = 0) -> list[float | None]:
    """The average of each step, together with the steps around it. None where there is nothing."""
    groups = [[values[day] for day in days if day in values] for days in steps(period)]
    averages = []
    for number in range(len(groups)):
        around = groups[max(number - reach, 0) : number + reach + 1]
        near = [value for each in around for value in each]
        # Days that are still to come stay empty, even close to today.
        averages.append(round(mean(near), 2) if near and any(groups[number:]) else None)
    return averages


def only_in(values: dict[date, float], days: Iterable[date]) -> dict[date, float]:
    return {day: values[day] for day in days if day in values}


def write(day: date) -> str:
    return f"{day.day} {day:%B}"
