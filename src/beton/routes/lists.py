"""The lists that are yours: habits, ratings and the questions of the evening review.

You change them on the pages that use them, so every answer is that page again.
"""

import json
from datetime import date
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Form, Request, Response
from fastapi.responses import RedirectResponse

from beton.database import Database, plain, save_row
from beton.habits import names_with_days, rename
from beton.preferences import change_preferences, load_preferences
from beton.tables import HabitCheck, ReviewAnswer, Score

router = APIRouter(prefix="/lists/{name}")

ListName = Literal["habits", "ratings", "questions"]
Entry = Annotated[str, Form()]
DAYS = {"habits": HabitCheck.habit, "ratings": Score.rating}  # what has a list's entries


@router.post("")
def add_entry(request: Request, database: Database, name: ListName, entry: Entry):
    entries, entry = getattr(load_preferences(), name), entry.strip()
    if same := find_same(entries, entry):
        return refuse(same)
    if entry:
        entry = find_same(known_names(database, name), entry) or entry
        change_preferences(**{name: [*entries, entry]})
    return show_page_again(request)


@router.put("")
def rename_entry(
    request: Request,
    database: Database,
    name: ListName,
    old: Entry,
    new: Entry,
    day: Annotated[date | None, Form()] = None,
    join: Annotated[bool, Form()] = False,
):
    """Give an entry another name. The days of a habit or rating come along.

    For a question only the answer of the day you see does. The older ones answered the old one.
    """
    entries, new = getattr(load_preferences(), name), new.strip()
    if not new or new == old or old not in entries:
        return show_page_again(request)
    if same := find_same([each for each in entries if each != old], new):
        return refuse(same)
    removed = [each for each in known_names(database, name) if each != old]
    if same := find_same(removed, new):
        if not join:
            return answer_with(ask=f"“{same}” has days from before. Put both together for good?")
        new = same
    if name in DAYS:
        rename(database, DAYS[name], old, new)
    elif answer := database.get(ReviewAnswer, (day, old)):
        save_row(database, ReviewAnswer(day=day, question=new, text=answer.text))
        database.delete(answer)
        database.commit()
    change_preferences(**{name: [new if entry == old else entry for entry in entries]})
    return show_page_again(request)


@router.post("/up")
def move_up(request: Request, name: ListName, entry: Entry):
    entries = getattr(load_preferences(), name)
    place = entries.index(entry) if entry in entries else 0
    if place:
        entries[place - 1 : place + 1] = entry, entries[place - 1]
        change_preferences(**{name: entries})
    return show_page_again(request)


@router.delete("")
def remove_entry(request: Request, name: ListName, entry: str):
    """Take an entry off the list. Its days stay, for when it comes back."""
    entries = getattr(load_preferences(), name)
    change_preferences(**{name: [each for each in entries if each != entry]})
    return show_page_again(request)


def show_page_again(request: Request):
    page = urlsplit(request.headers.get("hx-current-url", "/habits")).path
    return RedirectResponse(page, status_code=303)


def known_names(database: Database, name: ListName) -> list[str]:
    return names_with_days(database, DAYS[name]) if name in DAYS else []


def find_same(entries: list[str], entry: str) -> str | None:
    """ "read" is the same as "Read"."""
    return next((each for each in entries if plain(each) == plain(entry)), None)


def refuse(entry: str):
    """Two with the same name would share their days. What was typed stays in its field."""
    return answer_with(tell=f"You already have “{entry}”")


def answer_with(**events: str):
    return Response(status_code=204, headers={"HX-Trigger": json.dumps(events)})
