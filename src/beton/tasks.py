"""Tasks, and how they move in and out of a day's plan."""

from datetime import date

from sqlmodel import Session, select

from beton.reading import read_plan
from beton.repeats import skip_day
from beton.tables import PlanItem, Task


def open_tasks(database: Session) -> list[Task]:
    """Unfinished tasks that are not planned for today or later."""
    planned = select(PlanItem.id).where(PlanItem.day >= date.today())
    return database.exec(
        select(Task)
        .where(Task.done_on.is_(None))
        .where(Task.plan_id.is_(None) | Task.plan_id.not_in(planned))
        .order_by(Task.due.is_(None), Task.due, Task.id)
    ).all()


def put_into_plan(database: Session, task: Task, day: date) -> None:
    item = read_plan(task.title, day)
    database.add(item)
    database.flush()  # gives the item its id
    task.plan_id = item.id
    database.add(task)
    database.commit()


def change_task(database: Session, task: Task, title: str, due: date | None) -> None:
    """Correct a task, and the plan item that was made from it."""
    is_renamed = title != task.title
    task.title, task.due = title, due
    database.add(task)
    if is_renamed and (item := plan_item_of(database, task)):
        corrected = read_plan(title, item.day)
        item.title = corrected.title
        item.start = corrected.start or item.start
        item.end = corrected.end or item.end
        database.add(item)
    database.commit()


def take_out_of_plan(database: Session, task: Task) -> None:
    """Remove a task from the day it is planned for, but leave past days as they were."""
    item = plan_item_of(database, task)
    if item and not item.done and item.day >= date.today():
        skip_day(database, item)
        database.delete(item)
    task.plan_id = None
    database.add(task)


def plan_item_of(database: Session, task: Task) -> PlanItem | None:
    return database.get(PlanItem, task.plan_id) if task.plan_id else None


def task_of(database: Session, item: PlanItem) -> Task | None:
    return database.exec(select(Task).where(Task.plan_id == item.id)).first()


def follow_plan(database: Session, item: PlanItem) -> None:
    """Tick or untick the task that a plan item was made from. On a past day you did it then."""
    if task := task_of(database, item):
        task.done_on = min(item.day, date.today()) if item.done else None
        database.add(task)


def switch_task(database: Session, task: Task, day: date | None = None) -> None:
    """Tick or untick a task, together with its plan item. A day that is over stays as it was.

    On the page of a day, a task you finished later is still open, so you can tick it there too.
    """
    is_done = task.done_on == day if day else task.done_on is not None
    task.done_on = None if is_done else day or date.today()
    item = plan_item_of(database, task)
    if item and (item.done or item.day >= date.today()):
        item.done = task.done_on is not None
        if item.done:
            item.day = min(item.day, task.done_on)  # you did it before the day you planned it for
        database.add(item)
    database.add(task)
    database.commit()


def group_tasks(database: Session) -> dict[str, list[tuple[Task, date | None]]]:
    """Unfinished tasks by urgency, each with the day it is planned for."""
    today = date.today()
    groups = {"Overdue": [], "Today": [], "Coming up": [], "No date": []}
    rows = database.exec(
        select(Task, PlanItem.day)
        .join(PlanItem, PlanItem.id == Task.plan_id, isouter=True)
        .where(Task.done_on.is_(None))
        .order_by(Task.due, Task.id)
    )
    for task, planned in rows:
        planned = planned if planned and planned >= today else None
        if task.due is None:
            group = "Today" if planned == today else "No date"
        elif task.due < today:
            group = "Overdue"
        else:
            group = "Today" if today in (task.due, planned) else "Coming up"
        groups[group].append((task, planned))
    return groups


def summarise(groups: dict[str, list]) -> tuple[int, str]:
    """How much is open, for the top of the page."""
    count, overdue = sum(map(len, groups.values())), len(groups["Overdue"])
    if not count:
        return 0, "Nothing to do"
    return count, f"open, {overdue} overdue" if overdue else "open"


def finished_tasks(database: Session) -> list[Task]:
    newest_first = (
        select(Task).where(Task.done_on.is_not(None)).order_by(Task.done_on.desc(), Task.id.desc())
    )
    return database.exec(newest_first).all()
