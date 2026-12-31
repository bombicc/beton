"""The tasks page."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Request, Response

from beton.database import Database, find
from beton.reading import read_day
from beton.tables import Task
from beton.tasks import (
    change_task,
    finished_tasks,
    group_tasks,
    put_into_plan,
    summarise,
    switch_task,
    take_out_of_plan,
)
from beton.templating import render

router = APIRouter()


@router.get("")
def tasks(request: Request, database: Database):
    return show(request, database, "tasks.html")


@router.post("")
def add_task(
    request: Request,
    database: Database,
    title: Annotated[str, Form()],
    due: Annotated[date | None, Form()] = None,
    quick: Annotated[bool, Form()] = False,
):
    """Add a task. A quick one comes from another page, which has no list to update."""
    words, day = (title.strip(), due) if due else read_day(title, date.today())
    if words:
        database.add(Task(title=words, due=day))
        database.commit()
    return Response(status_code=204) if quick else show(request, database)


@router.put("/{task_id}")
def edit_task(
    request: Request,
    database: Database,
    task_id: int,
    title: Annotated[str, Form()],
    due: Annotated[date | None, Form()] = None,
):
    task = find(database, Task, task_id)
    change_task(database, task, title.strip() or task.title, due)
    return show(request, database)


@router.post("/{task_id}/done")
def tick_task(request: Request, database: Database, task_id: int):
    switch_task(database, find(database, Task, task_id))
    return show(request, database)


@router.post("/{task_id}/today")
def plan_task_today(request: Request, database: Database, task_id: int):
    put_into_plan(database, find(database, Task, task_id), date.today())
    return show(request, database)


@router.delete("/{task_id}/plan")
def undo_planning(request: Request, database: Database, task_id: int):
    take_out_of_plan(database, find(database, Task, task_id))
    database.commit()
    return show(request, database)


@router.delete("/{task_id}")
def remove_task(request: Request, database: Database, task_id: int):
    task = find(database, Task, task_id)
    take_out_of_plan(database, task)
    database.delete(task)
    database.commit()
    return show(request, database)


def show(request: Request, database: Database, template: str = "task_list.html"):
    groups = group_tasks(database)
    return render(
        request,
        template,
        summary=summarise(groups),
        groups=groups,
        finished=finished_tasks(database),
    )
