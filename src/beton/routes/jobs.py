"""The board of job applications, and the page of a single one."""

from datetime import date
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Form, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, NaiveDatetime

from beton.database import Database, find
from beton.jobs import (
    STAGES,
    all_changes,
    applications_by_stage,
    history,
    move_to_stage,
    summarise,
)
from beton.links import complete_link
from beton.tables import Application, StageChange
from beton.templating import render

router = APIRouter()

Stage = Literal["Saved", "Applied", "Interview", "Offer", "Rejected"]


class Details(BaseModel):
    """The form on an application's page."""

    company: str = ""
    role: str = ""
    applied_on: date | None = None
    follow_up: date | None = None
    interview: NaiveDatetime | None = None
    link: str = ""
    location: str = ""
    salary: str = ""
    contact: str = ""
    cv: str = ""
    notes: str = ""


@router.get("")
def board(request: Request, database: Database):
    return show(request, database, "jobs.html")


@router.post("")
def add_application(
    request: Request,
    database: Database,
    company: Annotated[str, Form()],
    role: Annotated[str, Form()] = "",
    stage: Annotated[Stage, Form()] = "Applied",
):
    if company.strip():
        new = Application(company=company.strip(), role=role.strip())
        move_to_stage(database, new, stage)
    return show(request, database)


@router.get("/{application_id}")
def application_page(request: Request, database: Database, application_id: int):
    application = find(database, Application, application_id)
    return render(
        request,
        "job.html",
        job=application,
        stages=STAGES,
        history=history(database, application),
    )


@router.put("/{application_id}")
def change_details(
    request: Request, database: Database, application_id: int, details: Annotated[Details, Form()]
):
    application = find(database, Application, application_id)
    details.company = details.company.strip() or application.company
    details.link = complete_link(details.link)
    application.sqlmodel_update(details.model_dump())
    database.add(application)
    for change in all_changes(database, application):
        if change.stage == "Applied" and details.applied_on:
            change.day = details.applied_on
    database.commit()
    return render(request, "job_rest.html", job=application, history=history(database, application))


@router.put("/{application_id}/history/{change_id}")
def correct_history(
    database: Database,
    application_id: int,
    change_id: int,
    day: Annotated[date, Form(ge=date(2000, 1, 1), le=date(2999, 12, 31))],
):
    """Say when it really happened, for what you add later."""
    change = find(database, StageChange, change_id)
    if change.application_id != application_id:
        raise HTTPException(status_code=404)
    change.day = day
    database.add(change)
    database.commit()
    return Response(status_code=204)


@router.post("/{application_id}/stage")
def change_stage(
    request: Request, database: Database, application_id: int, stage: Annotated[Stage, Form()]
):
    application = find(database, Application, application_id)
    if application.stage != stage:
        move_to_stage(database, application, stage)
    if urlsplit(request.headers.get("hx-current-url", "")).path == f"/jobs/{application_id}":
        return RedirectResponse(f"/jobs/{application_id}", status_code=303)
    return show(request, database)


@router.delete("/{application_id}")
def remove_application(database: Database, application_id: int):
    application = find(database, Application, application_id)
    for change in all_changes(database, application):
        database.delete(change)
    database.delete(application)
    database.commit()
    return Response(headers={"HX-Redirect": "/jobs"})


def show(request: Request, database: Database, template: str = "job_board.html"):
    stages = applications_by_stage(database)
    return render(request, template, summary=summarise(stages), stages=stages)
