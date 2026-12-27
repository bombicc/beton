"""Topics you are learning, with their courses, books and links."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Request, Response
from sqlmodel import select

from beton.database import Database, find
from beton.links import complete_link
from beton.tables import Resource, Topic
from beton.templating import render

router = APIRouter()


@router.get("")
def learning(request: Request, database: Database):
    return show(request, database, "learning.html")


@router.post("")
def add_topic(request: Request, database: Database, name: Annotated[str, Form()]):
    if name.strip():
        database.add(Topic(name=name.strip()))
        database.commit()
    return show(request, database)


@router.put("/{topic_id}")
def rename_topic(request: Request, database: Database, topic_id: int, name: Annotated[str, Form()]):
    topic = find(database, Topic, topic_id)
    topic.name = name.strip() or topic.name
    database.add(topic)
    database.commit()
    return show(request, database)


@router.delete("/{topic_id}")
def remove_topic(request: Request, database: Database, topic_id: int):
    topic = find(database, Topic, topic_id)
    for resource in database.exec(select(Resource).where(Resource.topic_id == topic_id)):
        database.delete(resource)
    database.delete(topic)
    database.commit()
    return show(request, database)


@router.post("/{topic_id}/resources")
def add_resource(
    request: Request,
    database: Database,
    topic_id: int,
    title: Annotated[str, Form()],
    link: Annotated[str, Form()] = "",
):
    topic = find(database, Topic, topic_id)
    if title.strip():
        database.add(Resource(topic_id=topic.id, title=title.strip(), link=complete_link(link)))
        database.commit()
    return show(request, database)


@router.put("/resources/{resource_id}")
def edit_resource(
    request: Request,
    database: Database,
    resource_id: int,
    title: Annotated[str, Form()],
    link: Annotated[str, Form()] = "",
):
    resource = find(database, Resource, resource_id)
    resource.title = title.strip() or resource.title
    resource.link = complete_link(link)
    database.add(resource)
    database.commit()
    return show(request, database)


@router.put("/resources/{resource_id}/progress")
def change_progress(
    request: Request,
    database: Database,
    resource_id: int,
    progress: Annotated[int, Form(ge=0, le=100)],
):
    """Save the progress. The list only changes when something is finished or reopened."""
    resource = find(database, Resource, resource_id)
    was_finished = resource.finished_on is not None
    resource.progress = progress
    resource.finished_on = (resource.finished_on or date.today()) if progress == 100 else None
    database.add(resource)
    database.commit()
    if was_finished or resource.finished_on:
        return show(request, database)
    return Response(status_code=204)


@router.delete("/resources/{resource_id}")
def remove_resource(request: Request, database: Database, resource_id: int):
    database.delete(find(database, Resource, resource_id))
    database.commit()
    return show(request, database)


def show(request: Request, database: Database, template: str = "topics.html"):
    resources = {topic: [] for topic in database.exec(select(Topic.id))}
    for resource in database.exec(select(Resource).order_by(Resource.id)):
        resources[resource.topic_id].append(resource)
    topics = database.exec(select(Topic).order_by(Topic.id.desc())).all()
    everything = [resource for group in resources.values() for resource in group]
    finished = sum(resource.finished_on is not None for resource in everything)
    summary = (
        (finished, f"of {len(everything)} finished") if finished else (0, "Nothing finished yet")
    )
    return render(request, template, summary=summary, topics=topics, resources=resources)
