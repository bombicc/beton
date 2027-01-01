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


def change_item(database: Session, item: PlanItem, new: PlanItem, every: str | None) -> bool:
    """Correct an item and how often it repeats. Later days follow, earlier ones stay.

    Says whether other days may have changed with it.
    """
    repeat = repeats_on(database, item.day).get(item.id)
    before = repeat.every if repeat else NEVER
    every = every or before
    if (item.title, item.start, item.end, before) == (new.title, new.start, new.end, every):
        return False
    if repeat:  # earlier days nobody looked at yet still get the old text
        fill_days(database, repeat.since, item.day - timedelta(days=1))
    with one_at_a_time(database):
        copy_text(new, item)
        database.add(item)
        if every != NEVER:
            repeat = repeat or start_repeat(database, item)
            copy_text(new, repeat)
            repeat.every, repeat.since = every, item.day
            database.add(repeat)
            for filled, later in untouched_after(database, repeat, item.day):
                if falls_on(repeat, later.day):
                    copy_text(new, later)
                else:
                    database.delete(filled)
                    database.delete(later)
        elif repeat:
            for _filled, later in untouched_after(database, repeat, item.day):
                database.delete(later)
            database.exec(delete(RepeatDay).where(RepeatDay.repeat_id == repeat.id))
            database.delete(repeat)
        database.commit()
    return repeat is not None


def copy_text(source: PlanItem, target: PlanItem | Repeat) -> None:
    target.title, target.start, target.end = source.title, source.start, source.end


def start_repeat(database: Session, item: PlanItem) -> Repeat:
    repeat = Repeat(title=item.title, every=NEVER, since=item.day)
    database.add(repeat)
    database.flush()  # gives the repeat its id
    database.add(RepeatDay(repeat_id=repeat.id, day=item.day, plan_id=item.id))
    return repeat


def untouched_after(database: Session, repeat: Repeat, day: date) -> list:
    """The items of later days, without those you ticked or gave another day."""
    return database.exec(
        select(RepeatDay, PlanItem)
        .join(PlanItem, PlanItem.id == RepeatDay.plan_id)
        .where(RepeatDay.repeat_id == repeat.id, RepeatDay.day > day)
        .where(PlanItem.day == RepeatDay.day, ~PlanItem.done)
    ).all()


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
