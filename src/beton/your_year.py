"""The last year: each day as a square, and each week next to your average."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cached_property
from math import ceil
from statistics import mean

from sqlmodel import Session

from beton.calendar import Square, get_squares
from beton.habits import (
    Cell,
    days_checked,
    done_or_not,
    habit_cell,
    hours_slept,
    scored,
    scores_of,
    slept,
)
from beton.preferences import load_preferences

WEEKS = 53
LATELY = 4  # weeks
ENOUGH_DAYS = 7  # for an average
ENOUGH_TIMES = 3  # for a weekday to be your best
SMALLEST_GRAPH = 0.4  # of all possible values
Values = dict[date, float]


@dataclass(frozen=True)
class Scale:
    """How high the values go, and how to write them."""

    top: float
    write: Callable[[float], str]
    short: Callable[[float], str]
    average: str
    best_day: str
    write_week: Callable[[list[float]], str] | None = None


@dataclass(frozen=True)
class Week:
    """A column that grows up or down from the line of your average."""

    monday: date
    value: float
    label: str


@dataclass(frozen=True)
class Year:
    id: str
    name: str
    values: Values
    squares: list[Square | Cell]
    scale: Scale

    @cached_property
    def average(self) -> float:
        return mean(self.values.values())

    @property
    def average_label(self) -> str:
        return self.scale.write(self.average).removesuffix(" a week")

    @property
    def sentence(self) -> str:
        """What the picture says, in words."""
        if not self.has_average:
            return self.so_far
        words = self.scale.average.format(name=self.name, value=self.scale.write(self.average))
        written = {day: self.scale.short(value) for day, value in self.weekdays.items()}
        highest = max(self.weekdays.values())
        best = [day for day in written if written[day] == self.scale.short(highest)]
        times = [day.weekday() for day in self.values]
        if self.has_enough and len(best) == 1 and times.count(best[0]) >= ENOUGH_TIMES:
            words += " " + self.scale.best_day.format(day=f"{first_day() + timedelta(best[0]):%A}")
        return words

    @property
    def has_average(self) -> bool:
        return len(self.values) >= ENOUGH_DAYS

    @property
    def so_far(self) -> str:
        # A habit also knows the days without a tick, and those don't count here
        number = sum(1 for value in self.values.values() if value or not self.scale.write_week)
        return f"{number} day{'s' if number > 1 else ''} so far"

    @property
    def lately(self) -> str:
        """The last weeks next to your average."""
        found = self.last_weeks
        if not found:
            return ""
        now, usual = self.scale.write(mean(found)), self.scale.write(self.average)
        if now == usual:
            return f"The last {LATELY} weeks: {now}, just like your average."
        side = "above" if mean(found) > self.average else "below"
        return f"The last {LATELY} weeks: {now}, {side} your average of {usual}."

    @property
    def last_weeks(self) -> list[float]:
        return self.between(this_monday() - timedelta(weeks=LATELY - 1), LATELY * 7)

    @property
    def has_enough(self) -> bool:
        return self.has_average and sum(1 for week in self.weeks if week) > LATELY

    @cached_property
    def weekdays(self) -> dict[int, float]:
        """The average of all Mondays, all Tuesdays and so on."""
        days = {number: [] for number in range(7)}
        for day, value in self.values.items():
            days[day.weekday()].append(value)
        return {number: mean(values) for number, values in days.items() if values}

    @cached_property
    def weeks(self) -> list[Week | None]:
        """None where there is nothing."""
        weeks = []
        for monday in (first_day() + timedelta(weeks=number) for number in range(WEEKS)):
            found = self.between(monday, 7)
            write = self.scale.write_week or (lambda values: self.scale.write(mean(values)))
            weeks.append(Week(monday, mean(found), write(found)) if found else None)
        return weeks

    @cached_property
    def lowest_and_highest(self) -> tuple[float, float]:
        """The graph shows only what the weeks need, but small changes must not look big."""
        values = [week.value for week in self.weeks if week]
        lowest, highest = min(values), max(values)
        missing = max(SMALLEST_GRAPH * self.scale.top - (highest - lowest), 0)
        return lowest - missing / 2, highest + missing / 2

    def height(self, value: float) -> float:
        """Where a value stands in the graph, in percent."""
        lowest, highest = self.lowest_and_highest
        return round(100 * (value - lowest) / (highest - lowest), 1)

    def between(self, first: date, days: int) -> list[float]:
        found = (first + timedelta(days=number) for number in range(days))
        return [self.values[day] for day in found if day in self.values]


def percent(value: float) -> str:
    return f"{value:.0f}%"


PLAN = Scale(
    100,
    percent,
    percent,
    "On an average day, you finish {value} of your plan.",
    "{day} is your best day.",
)
RATING = Scale(
    5,
    "{:.1f}".format,
    "{:.1f}".format,
    "{name} is {value} of 5 on average.",
    "{day}s are the highest.",
)
HABIT = Scale(
    1,
    lambda value: f"{7 * value:.1f} days a week" if 7 * value >= 0.1 else "less than once a week",
    lambda value: percent(100 * value),
    "{name}: {value} on average.",
    "Most often on {day}s.",
    lambda values: f"{sum(values)} of {len(values)} days",
)


def sleep_scale(hours: Values) -> Scale:
    longest = ceil(max([8, *hours.values()]))
    average, best_day = "You sleep {value} on average.", "You sleep longest on {day}s."
    return Scale(longest, "{:.1f} hours".format, "{:.1f} h".format, average, best_day)


def get_years(database: Session) -> list[Year]:
    """Your plan, then what you use now in your own order. What has nothing yet is left out."""
    preferences, days = load_preferences(), days_shown()
    squares = get_squares(database, days)
    plans = {
        square.day: 100 * square.done / square.planned
        for square in squares
        if square.planned and square.day < date.today()  # today isn't over
    }
    years = [Year("plan", "Plan", plans, squares, PLAN)]

    def add(id: str, name: str, values: Values, cell: Callable, scale: Scale) -> None:
        shown = {day: values[day] for day in days if day in values}
        years.append(Year(id, name, shown, [cell(day, values.get(day)) for day in days], scale))

    if "habits" not in preferences.disabled_modules:
        for rating in preferences.ratings:
            add(f"rating {rating}", rating, scores_of(database, rating), scored, RATING)
        if preferences.sleep:
            hours = hours_slept(database)
            add("sleep", "Slept", hours, slept, sleep_scale(hours))
        for habit in preferences.habits:
            done = done_or_not(days_checked(database, habit))
            add(f"habit {habit}", habit, done, habit_cell, HABIT)
    return [year for year in years if year.values]


def this_monday() -> date:
    return date.today() - timedelta(days=date.today().weekday())


def first_day() -> date:
    return this_monday() - timedelta(weeks=WEEKS - 1)


def days_shown() -> list[date]:
    number_of_days = (date.today() - first_day()).days + 1
    return [first_day() + timedelta(days=number) for number in range(number_of_days)]


def month_columns() -> dict[int, date]:
    """In which week each month begins. The first name needs some place before the next one."""
    begins = {(day - first_day()).days // 7: day for day in days_shown() if day.day == 1}
    if min(begins) > 2:
        begins = {0: first_day()} | begins
    return begins


def example_year() -> Year:
    """What it could look like, for somebody who switched the examples on."""
    squares = [Square(day, planned=5, done=day.toordinal() * 7 % 11 % 6) for day in days_shown()]
    values = {square.day: 20 * square.done for square in squares}
    return Year("example", "Plan", values, squares, PLAN)
