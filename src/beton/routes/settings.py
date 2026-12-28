"""The settings screen. Every change is saved immediately."""

from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Form, Request, Response

from beton.export import get_safety_copies
from beton.preferences import Appearance, load_preferences, save_preferences
from beton.templating import render

router = APIRouter(prefix="/settings")

ListName = Literal["habits", "questions"]


@router.get("")
def settings(request: Request):
    return render(request, "settings.html", safety_copies=get_safety_copies())


@router.post("/appearance")
def change_appearance(appearance: Annotated[Appearance, Form()]):
    save_preferences(
        load_preferences().model_copy(update=appearance.model_dump(exclude_unset=True))
    )
    return Response(status_code=204)


@router.post("/modules/{module_id}")
def switch_module(request: Request, module_id: str, enabled: Annotated[bool, Form()] = False):
    """Switch a module on or off and return the updated menu links."""
    preferences = load_preferences()
    if enabled:
        preferences.disabled_modules.discard(module_id)
    else:
        preferences.disabled_modules.add(module_id)
    save_preferences(preferences)
    page = urlsplit(request.headers.get("hx-current-url", "/settings"))
    return render(request, "menu.html", path=page.path)


@router.post("/{name}")
def add_entry(request: Request, name: ListName, entry: Annotated[str, Form()]):
    return save_entries(request, name, [*getattr(load_preferences(), name), entry])


@router.put("/{name}")
def change_entries(
    request: Request, name: ListName, entry: Annotated[list[str], Form(default_factory=list)]
):
    return save_entries(request, name, entry)


def save_entries(request: Request, name: ListName, entries: list[str]):
    """Save a list without blanks or repeats, and show it again if there were any."""
    kept = list(dict.fromkeys(entry.strip() for entry in entries if entry.strip()))
    save_preferences(load_preferences().model_copy(update={name: kept}))
    page = render(request, "entries.html", name=name)
    if len(kept) < len(entries):
        page.headers.update({"HX-Retarget": f"#{name}", "HX-Reswap": "outerHTML"})
    return page
