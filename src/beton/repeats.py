"""Plan items that come back by themselves.

Each day gets an ordinary plan item of its own, made the first time the day is shown.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from threading import Lock

from sqlalchemy import delete, update
from sqlmodel import Session, select

from beton.tables import PlanItem, Repeat, RepeatDay

NEVER = "never"
changing = Lock()


def falls_on(repeat: Repeat, day: date) -> bool:
    if repeat.every == "weekly":
        return day.weekday() == repeat.since.weekday()
    return repeat.every == "daily" or day.weekday() < 5 or day == repeat.since


@contextmanager
def one_at_a_time(database: Session) -> Iterator[None]:
    """Pages that open together must not add the same thing twice."""
    database.connection()  # before waiting, or the pages that wait could hold every connection
    with changing:
        yield


def fill_days(database: Session, first: date, last: date) -> None:
    """Add what repeats to these days, once per day, so what you remove stays away.

    Call this before reading the days: saving makes the session forget what it has read.
    """
    with one_at_a_time(database):
        in_range = RepeatDay.day.between(first, last)
        filled = set(database.exec(select(RepeatDay.repeat_id, RepeatDay.day).where(in_range)))
        missing = [
            (repeat, day)
            for repeat in database.exec(select(Repeat).where(Repeat.since <= last))
            for day in days_between(max(first, repeat.since), last)
            if falls_on(repeat, day) and (repeat.id, day) not in filled
        ]
        for repeat, day in missing:
            item = PlanItem(day=day, title=repeat.title, start=repeat.start, end=repeat.end)
            database.add(item)
            database.flush()  # gives the item its id
            database.add(RepeatDay(repeat_id=repeat.id, day=day, plan_id=item.id))
        if missing:
            database.commit()


def days_between(first: date, last: date) -> list[date]:
    return [first + timedelta(days=number) for number in range((last - first).days + 1)]


def change_item(
    database: Session,
    item: PlanItem,
    new: PlanItem,
    every: str | None,
    day: date,
    later: bool,
) -> bool:
    """Correct an item, its day and how often it repeats. Earlier days always stay.

    Other days get the new text, and a weekly item its new weekday, only if "later" is true
    or the rhythm is another one.
    Says whether other days may have changed.
    """
    repeat = repeats_on(database, item.day).get(item.id)
    before = repeat.every if repeat else NEVER
    every = every or before
    later = later or every != before
    is_same = text_of(item) == text_of(new) and item.day == day
    if every == before and (is_same or not repeat or not later):
        copy_text(new, item)
        item.day = day
        database.add(item)
        database.commit()
        return False
    if repeat:  # earlier days nobody looked at yet still get the old text
        fill_days(database, repeat.since, item.day - timedelta(days=1))
    with one_at_a_time(database):
        old_day, item.day = item.day, day
        copy_text(new, item)
        database.add(item)
        if repeat:
            change_repeat(database, repeat, item, every, old_day, later)
        else:
            start_repeat(database, item, every)
        database.commit()
    return True


def change_repeat(
    database: Session, repeat: Repeat, item: PlanItem, every: str, old_day: date, later: bool
) -> None:
    """Change the days after one that was changed already."""
    following = untouched_after(database, repeat, old_day)
    rows = delete(RepeatDay).where(RepeatDay.repeat_id == repeat.id)
    if every == NEVER:
        for other in following:
            database.delete(other)
        database.exec(rows)
        database.delete(repeat)
        return
    start = old_day
    if later:
        copy_text(item, repeat)
        if every == "weekly" and item.day != old_day:
            start = item.day
            database.exec(rows.where(RepeatDay.day.in_([old_day, start])))
            database.add(RepeatDay(repeat_id=repeat.id, day=start, plan_id=item.id))
    repeat.every, repeat.since = every, first_day(every, start, repeat.since)
    database.add(repeat)
    for other in following:
        if not falls_on(repeat, other.day) or start == other.day != old_day:
            database.exec(rows.where(RepeatDay.plan_id == other.id))
            database.delete(other)
        elif later:
            copy_text(item, other)


def text_of(item: PlanItem | Repeat) -> tuple:
    return item.title, item.start, item.end


def copy_text(source: PlanItem, target: PlanItem | Repeat) -> None:
    target.title, target.start, target.end = source.title, source.start, source.end


def start_repeat(database: Session, item: PlanItem, every: str) -> None:
    """From a past day it starts today, so the days between stay as they were."""
    skip_day(database, item)  # a repeat it came from must not change or remove it anymore
    repeat = Repeat(every=every, since=first_day(every, item.day, date.today()))
    copy_text(item, repeat)
    database.add(repeat)
    database.flush()  # gives the repeat its id
    database.add(RepeatDay(repeat_id=repeat.id, day=item.day, plan_id=item.id))


def first_day(every: str, day: date, earliest: date) -> date:
    """The day itself, or if that is too early, the first one after it with the same rhythm."""
    first = max(day, earliest)
    while first != day and (
        (every == "weekly" and first.weekday() != day.weekday())
        or (every == "weekdays" and first.weekday() > 4)
    ):
        first += timedelta(days=1)
    return first


def untouched_after(database: Session, repeat: Repeat, day: date) -> list[PlanItem]:
    """The items of later days, without those you ticked, moved or gave another text."""
    found = database.exec(
        select(PlanItem)
        .join(RepeatDay, PlanItem.id == RepeatDay.plan_id)
        .where(RepeatDay.repeat_id == repeat.id, RepeatDay.day > day)
        .where(PlanItem.day == RepeatDay.day, ~PlanItem.done)
    )
    return [item for item in found if text_of(item) == text_of(repeat)]


def skip_day(database: Session, item: PlanItem) -> None:
    """Call before removing an item. Its day stays filled, so it doesn't come back.

    The id is cleared because after an import, a new item could get it.
    """
    database.exec(update(RepeatDay).where(RepeatDay.plan_id == item.id).values(plan_id=None))


def repeats_on(database: Session, day: date) -> dict[int, Repeat]:
    """The repeats behind a day's items, by the item's id.

    After a change of rhythm, days that no longer fit it are ordinary single items.
    """
    rows = select(RepeatDay.plan_id, Repeat).join(Repeat, Repeat.id == RepeatDay.repeat_id)
    found = database.exec(rows.where(RepeatDay.day == day))
    return {plan_id: repeat for plan_id, repeat in found if falls_on(repeat, day)}


def made_by_repeats():
    """Selects the items that were put into the plan by themselves."""
    return select(RepeatDay.plan_id).where(RepeatDay.plan_id.is_not(None))


def came_back_on(day: date):
    """Selects the items that have a newer one on this day, even if you removed that one."""
    repeats = select(RepeatDay.repeat_id).where(RepeatDay.day == day)
    return made_by_repeats().where(RepeatDay.repeat_id.in_(repeats))
