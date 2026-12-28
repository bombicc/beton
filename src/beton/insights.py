"""What the recorded days say when you look at them together."""

from calendar import day_name
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil
from statistics import mean, median

from sqlmodel import Session, func, select

from beton.jobs import is_later
from beton.preferences import load_preferences
from beton.tables import Application, DayRating, HabitCheck, PlanItem, StageChange

WEEKS = 12
ENOUGH_DAYS = 10  # fewer than this on either side says nothing
CLEAR_DIFFERENCE = 0.3  # between two averages out of 5


@dataclass(frozen=True)
class Bar:
    label: str
    value: float
    size: float  # percent of the longest bar


@dataclass(frozen=True)
class Week:
    label: str
    done: int
    planned: int


@dataclass(frozen=True)
class Difference:
    """Two average ratings: on the days with something, and on the days without."""

    with_it: float
    without: float

    @property
    def change(self) -> float:
        return round(self.with_it - self.without, 1)

    @property
    def shade(self) -> str:
        """Darker for a bigger change. What goes with worse days has no colour."""
        return "worse" if self.change < 0 else f"level-{min(ceil(self.change * 3), 5)}"


def make_bars(values: dict[str, float], longest: float | None = None) -> list[Bar]:
    longest = longest or max(values.values(), default=0) or 1
    return [Bar(label, value, 100 * value / longest) for label, value in values.items()]


def plan_per_day(database: Session) -> dict[date, tuple[int, int]]:
    """How much was planned and done, by day, from the Monday 12 weeks ago until today."""
    rows = database.exec(
        select(PlanItem.day, func.count(), func.count().filter(PlanItem.done))
        .where(PlanItem.day.between(first_monday(), date.today()))
        .group_by(PlanItem.day)
    )
    return {day: (planned, done) for day, planned, done in rows}


def first_monday() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday(), weeks=WEEKS - 1)


def by_week(plans: dict[date, tuple[int, int]]) -> list[Week]:
    """What was planned and done in each of the last 12 weeks. This week counts until today."""
    weeks = []
    for monday in (first_monday() + timedelta(weeks=number) for number in range(WEEKS)):
        days = [plans.get(monday + timedelta(days=number), (0, 0)) for number in range(7)]
        planned, done = (sum(counts) for counts in zip(*days, strict=True))
        weeks.append(Week(f"{monday.day} {monday:%b}", done, planned))
    return weeks


def by_weekday(plans: dict[date, tuple[int, int]]) -> list[Bar]:
    """Percent of the plan that got done on each day of the week. Today isn't over yet."""
    planned, done = Counter(), Counter()
    for day, (day_planned, day_done) in plans.items():
        if day < date.today():
            planned[day.weekday()] += day_planned
            done[day.weekday()] += day_done
    percents = {day_name[day]: round(100 * done[day] / planned[day]) for day in sorted(planned)}
    return make_bars(percents, longest=100)


def plan_followed(database: Session) -> int | None:
    """Percent of the last 30 days' plan that got done. Today isn't over, so it is left out."""
    today = date.today()
    planned, done = database.exec(
        select(func.count(), func.count().filter(PlanItem.done)).where(
            PlanItem.day >= today - timedelta(days=30), PlanItem.day < today
        )
    ).one()
    return round(100 * done / planned) if planned else None


def job_results(database: Session) -> tuple[list[Bar], int | None]:
    """How far applications got, and the usual number of days until a reply."""
    sent = select(Application).where(Application.applied_on.is_not(None))
    applied = database.exec(sent.where(Application.stage != "Saved")).all()
    stages = {job.id: job.stage for job in applied}
    changes = database.exec(select(StageChange).order_by(StageChange.id)).all()
    reached = {"Interview": set(), "Offer": set(), "Rejected": set()}
    first_reply = {}
    for change in changes:
        now = stages.get(change.application_id)
        if change.stage in reached and now and not is_later(change.stage, now):
            reached[change.stage].add(change.application_id)
            first_reply.setdefault(change.application_id, change.day)

    waits = [
        (first_reply[job.id] - job.applied_on).days for job in applied if job.id in first_reply
    ]
    waits = [days for days in waits if days > 0]  # zero means it was added after the reply
    bars = make_bars(
        {
            "Applied": len(applied),
            "Got a reply": len(first_reply),
            "Interview": len(reached["Interview"] | reached["Offer"]),
            "Offer": len(reached["Offer"]),
        }
    )
    return (bars if applied else []), (round(median(waits)) if waits else None)


def what_goes_with_mood(database: Session) -> dict[str, dict[str, Difference]]:
    """How mood and energy differ on days with good sleep and with each habit, over 90 days.

    What makes no clear difference is left out, and the biggest difference comes first.
    """
    start = date.today() - timedelta(days=90)
    ratings = database.exec(select(DayRating).where(DayRating.day >= start)).all()
    checks = database.exec(
        select(HabitCheck.day, HabitCheck.habit).where(HabitCheck.day >= start)
    ).all()

    preferences = load_preferences()
    enough, groups = preferences.good_sleep, {}
    if preferences.sleep:
        groups[f"{enough} hours of sleep or more"] = {
            rating.day: rating.sleep >= enough for rating in ratings if rating.sleep is not None
        }
    for habit in preferences.habits:
        done_on = {day for day, name in checks if name == habit}
        groups[habit] = {
            rating.day: rating.day in done_on
            for rating in ratings
            if done_on and rating.day >= min(done_on)  # days before the habit began don't count
        }

    comparisons = {}
    for name in [name for name in preferences.ratings if name != "sleep"]:
        scores = {rating.day: getattr(rating, name) for rating in ratings if getattr(rating, name)}
        for group, days in groups.items():
            with_it = [score for day, score in scores.items() if days.get(day) is True]
            without = [score for day, score in scores.items() if days.get(day) is False]
            if min(len(with_it), len(without)) < ENOUGH_DAYS:
                continue
            if abs(mean(with_it) - mean(without)) >= CLEAR_DIFFERENCE:
                averages = [round(float(mean(scores)), 1) for scores in (with_it, without)]
                comparisons.setdefault(group, {})[name.capitalize()] = Difference(*averages)

    def biggest(group: str) -> float:
        return max(abs(difference.change) for difference in comparisons[group].values())

    return {group: comparisons[group] for group in sorted(comparisons, key=biggest, reverse=True)}
