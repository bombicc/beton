"""Tasks, and how they move in and out of a day's plan."""

from datetime import date

from sqlmodel import Session, select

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
    item = PlanItem(day=day, title=task.title)
    database.add(item)
    database.flush()  # gives the item its id
    task.plan_id = item.id
    database.add(task)
    database.commit()


def follow_plan(database: Session, item: PlanItem, removed: bool = False) -> None:
    """Keep a task in step with the plan item it was put into."""
    task = database.exec(select(Task).where(Task.plan_id == item.id)).first()
    if task:
        task.done_on = date.today() if item.done else None
        task.plan_id = None if removed else item.id
        database.add(task)


def switch_task(database: Session, task: Task) -> None:
    """Tick or untick a task, together with its plan item."""
    task.done_on = None if task.done_on else date.today()
    database.add(task)
    item = database.get(PlanItem, task.plan_id) if task.plan_id else None
    if item:
        item.done = task.done_on is not None
        database.add(item)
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


def finished_tasks(database: Session) -> list[Task]:
    newest_first = select(Task).where(Task.done_on.is_not(None)).order_by(Task.done_on.desc())
    return database.exec(newest_first.limit(30)).all()
