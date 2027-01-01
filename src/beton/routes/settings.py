"""The settings screen. Every change is saved immediately."""

from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Form, Request, Response
from fastapi import Path as PathParameter

from beton.backups import get_copies
from beton.export import get_safety_copies
from beton.preferences import Choices, change_preferences, data_dir
from beton.templating import render

router = APIRouter(prefix="/settings")

ARROW = Path(__file__).parent.parent / "static" / "cursors" / "cobalt.svg"


@router.get("")
def settings(request: Request):
    return render(
        request,
        "settings.html",
        safety_copies=get_safety_copies(),
        copies=get_copies(data_dir()),
        data_dir=data_dir(),
    )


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
    """The look and the start screen go back to how Beton started. The rest stays."""
    change_preferences(**Choices().model_dump(exclude={"review"}))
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
