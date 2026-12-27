"""The settings screen. Every change is saved immediately."""

from typing import Annotated

from fastapi import APIRouter, Form, Request, Response

from beton.preferences import Appearance, load_preferences, save_preferences
from beton.templating import render

router = APIRouter(prefix="/settings")


@router.get("")
def settings(request: Request):
    return render(request, "settings.html")


@router.post("/appearance")
def change_appearance(appearance: Annotated[Appearance, Form()]):
    save_preferences(load_preferences().model_copy(update=appearance.model_dump()))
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
    return render(request, "menu.html")


@router.post("/habits")
def change_habits(habits: Annotated[str, Form()] = ""):
    """Save the habits, written one per line."""
    preferences = load_preferences()
    preferences.habits = list(
        dict.fromkeys(line.strip() for line in habits.splitlines() if line.strip())
    )
    save_preferences(preferences)
    return Response(status_code=204)
