"""Topics you are learning, with their courses, books and links."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Form, Request, Response
from sqlmodel import select

from beton.database import Database, find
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
        database.add(Resource(topic_id=topic.id, title=title.strip(), link=link.strip()))
        database.commit()
    return show(request, database)


@router.put("/resources/{resource_id}")
def change_progress(
    database: Database, resource_id: int, progress: Annotated[int, Form(ge=0, le=100)]
):
    resource = find(database, Resource, resource_id)
    resource.progress = progress
    resource.finished_on = (resource.finished_on or date.today()) if progress == 100 else None
    database.add(resource)
    database.commit()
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
    topics = database.exec(select(Topic).order_by(Topic.id)).all()
    return render(request, template, topics=topics, resources=resources)
