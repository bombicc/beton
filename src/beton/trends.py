"""One graph over time for every rating you use and every habit you have."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil, floor
from statistics import mean

from sqlmodel import Session, select

from beton.habits import days_checked
from beton.preferences import load_preferences
from beton.tables import DayRating

SPANS = {"month": 30, "quarter": 90, "year": 365}  # days
MOST_DOTS = 90  # with more days there is only room for the line


@dataclass(frozen=True)
class Dot:
    day: date
    column: int
    height: float  # percent
    label: str


@dataclass(frozen=True)
class Trend:
    name: str
    average: str
    top: str
    bottom: str
    lines: list[str]  # points for SVG, with a new line after days without anything
    dots: list[Dot]


@dataclass(frozen=True)
class Scale:
    low: float
    high: float
    write: Callable[[float], str]

    def height(self, value: float) -> float:
        return round(100 * (value - self.low) / (self.high - self.low), 1)


def get_trends(database: Session, span: str) -> list[Trend]:
    """What you use now, in your own order. What has nothing in this time is left out."""
    preferences, trends = load_preferences(), []
    ratings = database.exec(select(DayRating)).all()
    for name in preferences.ratings:
        values = {each.day: getattr(each, name) for each in ratings if getattr(each, name)}
        if recent := in_span(values, span):
            scale = hours(recent) if name == "sleep" else Scale(1, 5, lambda value: f"{value:g}")
            average = scale.write(round(mean(recent.values()), 1))
            title = "Slept" if name == "sleep" else name.capitalize()
            top, bottom = scale.write(scale.high), scale.write(scale.low)
            lines, dots = draw_lines(values, span, scale), draw_dots(recent, span, scale)
            trends.append(Trend(title, f"{average} on average", top, bottom, lines, dots))
    for habit in preferences.habits:
        values = done_or_not(days_checked(database, habit))
        if recent := in_span(values, span):
            average = f"{round(7 * mean(recent.values()), 1):g} days a week"
            lines = draw_lines(values, span, Scale(0, 1, str))
            trends.append(Trend(habit, average, "Daily", "Never", lines, dots=[]))
    return trends


def first_day(span: str) -> date:
    return date.today() - timedelta(days=SPANS[span] - 1)


def in_span(values: dict[date, float], span: str) -> dict[date, float]:
    return {day: value for day, value in values.items() if first_day(span) <= day <= date.today()}


def hours(slept: dict[date, float]) -> Scale:
    """From the shortest night to the longest."""
    low, high = floor(min(slept.values())), ceil(max(slept.values()))
    return Scale(low, max(high, low + 1), lambda value: f"{value:g} h")


def done_or_not(done: set[date]) -> dict[date, float]:
    """1 or 0 for each day since the habit began. Today only counts once it is done."""
    if not done:
        return {}
    days = (date.today() - min(done)).days
    return {day: 1 for day in done} | {
        day: 0 for number in range(days) if (day := min(done) + timedelta(days=number)) not in done
    }


def draw_lines(values: dict[date, float], span: str, scale: Scale) -> list[str]:
    """The average of the days around each day, so one odd day doesn't hide the trend."""
    days = SPANS[span]
    reach = max(3, days // 20)
    step = ceil(days / 90)  # a point for each day of a year is too many to see
    lines = [[]]
    for column in range((days - 1) % step, days, step):
        day = first_day(span) + timedelta(days=column)
        around = [day + timedelta(days=number) for number in range(-reach, reach + 1)]
        near = [values[each] for each in around if each in values]
        if len(near) > 1:
            x = round(100 * (column + 0.5) / days, 2)
            lines[-1].append(f"{x},{100 - scale.height(mean(near)):g}")
        elif lines[-1]:
            lines.append([])
    return [" ".join(points) for points in lines if points]


def draw_dots(values: dict[date, float], span: str, scale: Scale) -> list[Dot]:
    if SPANS[span] > MOST_DOTS:
        return []
    return [
        Dot(day, (day - first_day(span)).days + 1, scale.height(value), scale.write(value))
        for day, value in sorted(values.items())
    ]
