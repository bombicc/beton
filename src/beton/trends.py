"""How every rating you use and every habit you have changed over time."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil
from statistics import mean

from sqlmodel import Session, select

from beton.habits import days_checked
from beton.preferences import load_preferences
from beton.tables import DayRating

SPANS = {"month": 30, "quarter": 91, "year": 364}  # days
MOST_POINTS = 91
ENOUGH_DAYS = 7  # fewer than this is too little to compare with

Values = dict[date, float]


@dataclass(frozen=True)
class Scale:
    """How high a value stands in a graph, which lines are behind it and how to write it."""

    top: float
    lines: dict[float, str]
    write: Callable[[float], str]
    most_bars: int = MOST_POINTS  # with more days than this, a bar is a week

    def height(self, value: float) -> float:
        return round(100 * value / self.top, 1)


@dataclass(frozen=True)
class Bar:
    day: date
    height: float  # percent
    label: str


@dataclass(frozen=True)
class Trend:
    id: str
    name: str
    values: Values
    span: str
    scale: Scale
    unit: str

    @property
    def average(self) -> str:
        return f"{self.average_from(first_day(self.span)):g} {self.unit}"

    @property
    def change(self) -> str:
        """Compared with the same number of days before."""
        start = first_day(self.span)
        before = start - timedelta(days=SPANS[self.span])
        if min(len(self.between(before, start)), len(self.between(start))) < ENOUGH_DAYS:
            return ""
        old, new = self.average_from(before, start), self.average_from(start)
        if old == new:
            return "the same as before"
        return f"{'up' if new > old else 'down'} from {old:g} before"

    @property
    def lines(self) -> list[tuple[float, str]]:
        return [(self.scale.height(value), text) for value, text in self.scale.lines.items()]

    @property
    def has_weeks(self) -> bool:
        return SPANS[self.span] > self.scale.most_bars

    @property
    def bars(self) -> list[Bar | None]:
        """One for each day or week. None where there is nothing."""
        days, bars = 7 if self.has_weeks else 1, []
        for number in range(0, SPANS[self.span], days):
            day = first_day(self.span) + timedelta(days=number)
            found = self.between(day, day + timedelta(days=days))
            value = round(mean(found), 2) if found else 0
            bars.append(
                Bar(day, self.scale.height(value), self.scale.write(value)) if found else None
            )
        return bars

    @property
    def curves(self) -> list[list[tuple[float, float]]]:
        """The average of the days around each day, so one odd day doesn't hide the trend.

        They are points in percent. A new curve begins after days without anything.
        """
        days = SPANS[self.span]
        reach, step = max(3, days // 20), ceil(days / MOST_POINTS)
        curves = [[]]
        for number in range((days - 1) % step, days, step):
            day = first_day(self.span) + timedelta(days=number)
            near = self.between(day - timedelta(days=reach), day + timedelta(days=reach + 1))
            if len(near) > 1:
                x = round(100 * (number + 0.5) / days, 2)
                curves[-1].append((x, round(100 - self.scale.height(mean(near)), 1)))
            elif curves[-1]:
                curves.append([])
        return [points for points in curves if points]

    @property
    def frame(self) -> str:
        """The part of the graph with the curves, so a small picture still shows their shape."""
        heights = [y for points in self.curves for _x, y in points] or [50]
        size = max(max(heights) - min(heights), 25)
        return f"0 {(max(heights) + min(heights) - size) / 2:g} 100 {size:g}"

    def between(self, first: date, end: date | None = None) -> list[float]:
        """The values from the first day until the end, which is after today if you leave it out."""
        end = end or date.today() + timedelta(days=1)
        days = (first + timedelta(days=number) for number in range((end - first).days))
        return [self.values[day] for day in days if day in self.values]

    def average_from(self, first: date, end: date | None = None) -> float:
        average = mean(self.between(first, end))
        return round(7 * average if self.scale is HABIT else average, 1)


def write_habit(value: float) -> str:
    """For a day, or for the average of a week."""
    return {0: "Not done", 1: "Done"}.get(value, f"{round(7 * value)} of 7 days")


HABIT = Scale(1, {0: "Never", 1: "Daily"}, write_habit, most_bars=30)
RATING = Scale(5, {number: str(number) for number in range(1, 6)}, lambda value: f"{value:g}")


def get_trends(database: Session, span: str) -> list[Trend]:
    """What you use now, in your own order. What has nothing in this time is left out."""
    preferences, today = load_preferences(), date.today()
    ratings = database.exec(select(DayRating).where(DayRating.day <= today)).all()
    trends = []
    for name in preferences.ratings:
        values = {each.day: getattr(each, name) for each in ratings if getattr(each, name)}
        if name == "sleep":
            trends.append(Trend(name, "Slept", values, span, hours(values), "hours on average"))
        else:
            trends.append(Trend(name, name.capitalize(), values, span, RATING, "on average"))
    for habit in preferences.habits:
        values = done_or_not(days_checked(database, habit))
        trends.append(Trend(f"habit {habit}", habit, values, span, HABIT, "days a week"))
    return [trend for trend in trends if trend.between(first_day(span))]


def first_day(span: str) -> date:
    return date.today() - timedelta(days=SPANS[span] - 1)


def some_dates(span: str) -> list[date]:
    """Four dates to write under a graph, from its first day to today."""
    last = SPANS[span] - 1
    return [first_day(span) + timedelta(days=last * part // 3) for part in range(4)]


def hours(slept: Values) -> Scale:
    longest = ceil(max(slept.values(), default=8))
    lines = {number: f"{number} h" for number in range(0, longest + 1, 2 if longest < 13 else 4)}
    return Scale(longest, lines, lambda value: f"{round(value, 1):g} hours")


def done_or_not(done: set[date]) -> Values:
    """1 or 0 for each day since the habit began. Today only counts once it is done."""
    if not done:
        return {}
    first = min(done)
    days = [first + timedelta(days=number) for number in range((date.today() - first).days)]
    return {day: int(day in done) for day in days} | dict.fromkeys(done, 1)
