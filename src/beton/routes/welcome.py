"""The first start: tick what you need, see how it works, then begin."""

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from beton.preferences import is_first_start, load_preferences, save_preferences
from beton.templating import render

router = APIRouter(prefix="/welcome")


@router.get("")
def welcome(request: Request):
    return render(request, "welcome.html")


@router.post("")
def start():
    """Every tick is saved already. Without any, you start with an empty menu."""
    if is_first_start():
        save_preferences(load_preferences())
    return RedirectResponse("/", status_code=303)
