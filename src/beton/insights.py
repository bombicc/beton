"""What the recorded days say when you look at them together."""

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean, median

from sqlmodel import Session, func, select

from beton.jobs import is_later
from beton.preferences import load_preferences
from beton.tables import Application, DayRating, HabitCheck, PlanItem, StageChange

WEEKS = 12
GOOD_SLEEP = 7  # hours
ENOUGH_DAYS = 3  # fewer than this on either side says nothing


@dataclass(frozen=True)
class Bar:
    label: str
    value: float
    size: float  # percent of the longest bar


def make_bars(values: dict[str, float], longest: float | None = None) -> list[Bar]:
    longest = longest or max(values.values(), default=0) or 1
    return [Bar(label, value, 100 * value / longest) for label, value in values.items()]


def finished_per_day(database: Session) -> dict[date, int]:
    """Plan items done, by day, from the Monday 12 weeks ago."""
    rows = select(PlanItem.day, func.count()).where(PlanItem.done, PlanItem.day >= first_monday())
    return dict(database.exec(rows.group_by(PlanItem.day)).all())


def first_monday() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday(), weeks=WEEKS - 1)


def by_week(finished: dict[date, int]) -> list[Bar]:
    weeks = [first_monday() + timedelta(weeks=number) for number in range(WEEKS)]
    totals = {f"{monday.day} {monday:%b}": 0 for monday in weeks}
    for day, number in finished.items():
        monday = day - timedelta(days=day.weekday())
        if monday in weeks:
            totals[f"{monday.day} {monday:%b}"] += number
    return make_bars(totals)


def by_weekday(finished: dict[date, int]) -> list[Bar]:
    totals = dict.fromkeys(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), 0)
    names = list(totals)
    for day, number in finished.items():
        totals[names[day.weekday()]] += number
    return make_bars(totals)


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


def what_goes_with_mood(database: Session) -> dict[str, list[list[Bar]]]:
    """Average mood and energy with and without good sleep and each habit, over 90 days."""
    start = date.today() - timedelta(days=90)
    ratings = database.exec(select(DayRating).where(DayRating.day >= start)).all()
    checks = database.exec(
        select(HabitCheck.day, HabitCheck.habit).where(HabitCheck.day >= start)
    ).all()

    slept = {
        rating.day: rating.sleep >= GOOD_SLEEP for rating in ratings if rating.sleep is not None
    }
    groups = {("7 hours of sleep or more", "Less than 7 hours"): slept}
    for habit in load_preferences().habits:
        done_on = {day for day, name in checks if name == habit}
        groups[f"With “{habit}”", f"Without “{habit}”"] = {
            rating.day: rating.day in done_on for rating in ratings
        }

    comparisons = {}
    for name in ("mood", "energy"):
        scores = {rating.day: getattr(rating, name) for rating in ratings if getattr(rating, name)}
        for (yes, no), days in groups.items():
            with_it = [score for day, score in scores.items() if days.get(day) is True]
            without = [score for day, score in scores.items() if days.get(day) is False]
            if min(len(with_it), len(without)) >= ENOUGH_DAYS:
                averages = {yes: float(round(mean(with_it), 1)), no: float(round(mean(without), 1))}
                comparisons.setdefault(name.capitalize(), []).append(make_bars(averages, longest=5))
    return comparisons
