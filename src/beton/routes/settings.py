"""The settings screen. Every change is saved immediately."""

from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Form, Request, Response
from fastapi import Path as PathParameter

from beton.database import Database
from beton.export import get_safety_copies
from beton.habits import rename
from beton.preferences import Choices, change_preferences, data_dir, load_preferences
from beton.tables import HabitCheck, Score
from beton.templating import render

router = APIRouter(prefix="/settings")

ListName = Literal["habits", "ratings", "questions"]
RENAMED = {"habits": HabitCheck.habit, "ratings": Score.rating}  # where their days are
ARROW = Path(__file__).parent.parent / "static" / "cursors" / "cobalt.svg"


@router.get("")
def settings(request: Request):
    return render(request, "settings.html", safety_copies=get_safety_copies(), data_dir=data_dir())


@router.get("/arrow/{colour}.svg")
def draw_arrow(colour: Annotated[str, PathParameter(pattern="^[0-9a-f]{6}$")]):
    """The cursor in your own colour."""
    readable = f"oklch(from #{colour} clamp(.4, l, .51) c h)"  # as in tokens.css
    arrow = ARROW.read_text().replace("#2438f0", readable)
    return Response(arrow, media_type="image/svg+xml")


@router.post("/choices")
async def change_choices(request: Request, choices: Annotated[Choices, Form()]):
    sent = await request.form()  # some versions of FastAPI fill in the rest
    change_preferences(**choices.model_dump(include=set(sent)))
    return Response(status_code=204)


@router.post("/defaults")
def restore_defaults():
    """The choices go back to how Beton started. Modules and lists stay."""
    change_preferences(**Choices().model_dump())
    return Response(headers={"HX-Refresh": "true"})


@router.post("/modules")
def change_modules(
    request: Request,
    order: Annotated[list[str], Form()],
    enabled: Annotated[list[str], Form(default_factory=list)],
):
    """Save which modules are on and their order, and return the updated menu."""
    change_preferences(order=order, disabled_modules=set(order) - set(enabled))
    page = urlsplit(request.headers.get("hx-current-url", "/settings"))
    return render(request, "menu.html", path=page.path)


@router.post("/{name}")
def add_entry(request: Request, name: ListName, entry: Annotated[str, Form()]):
    return save_entries(request, name, [*getattr(load_preferences(), name), entry])


@router.put("/{name}")
def change_entries(
    request: Request,
    database: Database,
    name: ListName,
    entry: Annotated[list[str], Form(default_factory=list)],
):
    """Save the whole list. If one habit or rating has another text, it was renamed."""
    before, after = getattr(load_preferences(), name), [text.strip() for text in entry]
    changed = [pair for pair in zip(before, after, strict=False) if pair[0] != pair[1]]
    if name in RENAMED and len(before) == len(after) and len(changed) == 1:
        [(old, new)] = changed
        if new and new not in before:
            rename(database, RENAMED[name], old, new)
    return save_entries(request, name, entry)


def save_entries(request: Request, name: ListName, entries: list[str]):
    """Save a list without blanks or repeats, and show it again if there were any."""
    kept = list(dict.fromkeys(entry.strip() for entry in entries if entry.strip()))
    change_preferences(**{name: kept})
    page = render(request, "entries.html", name=name)
    if len(kept) < len(entries):
        page.headers.update({"HX-Retarget": f"#{name}", "HX-Reswap": "outerHTML"})
    return page
