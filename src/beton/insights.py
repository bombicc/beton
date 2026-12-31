"""What the recorded days say when you look at them together."""

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean, median

from sqlmodel import Session, select

from beton.habits import days_checked, done_or_not, hours_slept, scores_of
from beton.jobs import is_later
from beton.preferences import load_preferences
from beton.tables import Application, StageChange

ENOUGH_DAYS = 10  # fewer than this on either side says nothing
CLEAR_DIFFERENCE = 0.3  # between two averages out of 5


@dataclass(frozen=True)
class Bar:
    label: str
    value: int
    size: float  # percent of the longest bar


@dataclass(frozen=True)
class Difference:
    """Two average ratings: on the days with something, and on the days without."""

    with_it: float
    without: float

    @property
    def change(self) -> float:
        return round(self.with_it - self.without, 1)


def make_bars(values: dict[str, int]) -> list[Bar]:
    longest = max(values.values(), default=0) or 1
    return [Bar(label, value, 100 * value / longest) for label, value in values.items()]


def job_results(
    database: Session, first: date = date.min, last: date = date.max
) -> tuple[list[Bar], int | None]:
    """How far the applications sent in a time got, and the usual number of days until a reply."""
    sent = select(Application).where(Application.applied_on.between(first, last))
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


def enough_sleep(hours: float) -> str:
    return f"{hours:g} hours of sleep or more"


def what_goes_together(
    database: Session, first: date | None = None, last: date = date.max
) -> dict[str, dict[str, Difference]]:
    """How your ratings differ on days with good sleep and with each habit.

    Looks at the last 90 days, or at the time you ask for.
    What makes no clear difference is left out, and the biggest difference comes first.
    """
    preferences, first = load_preferences(), first or date.today() - timedelta(days=90)
    enough, groups = preferences.good_sleep, {}
    if preferences.sleep:
        slept = hours_slept(database)
        groups[enough_sleep(enough)] = {day: slept[day] >= enough for day in slept}
    for habit in preferences.habits:
        groups[habit] = done_or_not(days_checked(database, habit))

    comparisons = {}
    for rating in preferences.ratings:
        scores = scores_of(database, rating)
        scores = {day: score for day, score in scores.items() if first <= day <= last}
        for group, days in groups.items():
            with_it = [score for day, score in scores.items() if days.get(day) == 1]
            without = [score for day, score in scores.items() if days.get(day) == 0]
            if min(len(with_it), len(without)) < ENOUGH_DAYS:
                continue
            if abs(mean(with_it) - mean(without)) >= CLEAR_DIFFERENCE:
                averages = [round(float(mean(scores)), 1) for scores in (with_it, without)]
                comparisons.setdefault(group, {})[rating] = Difference(*averages)

    def biggest(group: str) -> float:
        return max(abs(difference.change) for difference in comparisons[group].values())

    return {group: comparisons[group] for group in sorted(comparisons, key=biggest, reverse=True)}
