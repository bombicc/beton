"""Notes: a title and a text, for things that don't belong to a day."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Form, Request, Response
from sqlmodel import select

from beton.database import Database, find
from beton.tables import Note
from beton.templating import render

router = APIRouter()


@router.get("")
def notes(request: Request, database: Database):
    newest_first = select(Note).order_by(Note.changed.desc(), Note.id.desc())
    found = database.exec(newest_first).all()
    words = {0: "No notes yet", 1: "note"}.get(len(found), "notes")
    return render(request, "notes.html", summary=(len(found), words), notes=found)


@router.post("")
def add_note(
    database: Database,
    title: Annotated[str, Form()],
    quick: Annotated[bool, Form()] = False,
):
    """Add a note and open it. A quick one is only saved, so you stay where you are."""
    if not title.strip():
        return Response(status_code=204)
    note = Note(title=one_line(title))
    database.add(note)
    database.commit()
    if quick:
        return Response(status_code=204)
    return Response(headers={"HX-Redirect": f"/notes/{note.id}"})


@router.get("/{note_id}")
def note_page(request: Request, database: Database, note_id: int):
    return render(request, "note.html", note=find(database, Note, note_id))


@router.put("/{note_id}")
def write_note(
    database: Database,
    note_id: int,
    title: Annotated[str, Form()] = "",
    text: Annotated[str, Form()] = "",
):
    note = find(database, Note, note_id)
    note.title = one_line(title) or "Untitled"
    note.text = text
    note.changed = datetime.now()
    database.add(note)
    database.commit()
    return Response(status_code=204)


@router.delete("/{note_id}")
def remove_note(database: Database, note_id: int):
    database.delete(find(database, Note, note_id))
    database.commit()
    return Response(headers={"HX-Redirect": "/notes"})


def one_line(title: str) -> str:
    return " ".join(title.split())
