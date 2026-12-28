"""The first start: pick what you need, then begin."""

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from beton.preferences import Preferences, is_first_start, save_preferences
from beton.templating import render

router = APIRouter(prefix="/welcome")


@router.get("")
def welcome(request: Request):
    return render(request, "welcome.html")


@router.post("")
def start():
    """Every choice is saved already. Without any, the defaults are saved."""
    if is_first_start():
        save_preferences(Preferences())
    return RedirectResponse("/", status_code=303)
