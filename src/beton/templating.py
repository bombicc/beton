"""Turn templates into pages."""

from calendar import day_name, month_name
from datetime import date, time
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from beton.files import is_picture, shape_of
from beton.links import LINK_PATTERN, is_web_link
from beton.modules import modules_in_order
from beton.preferences import are_settings_broken, load_preferences
from beton.reading import write_clock

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
templates.env.globals.update(
    today=date.today,
    month_names=month_name,
    day_names=day_name,
    clock=write_clock,
    are_settings_broken=are_settings_broken,
    evening=time(18),  # for examples of what you can type
    is_picture=is_picture,
    shape_of=shape_of,
    is_web_link=is_web_link,
    link_pattern=LINK_PATTERN,
)


def render(request: Request, template: str, status_code: int = 200, **context) -> HTMLResponse:
    """Render a template with the preferences and modules every page needs."""
    preferences = load_preferences()
    context |= {"preferences": preferences, "modules": modules_in_order(preferences.order)}
    return templates.TemplateResponse(request, template, context, status_code=status_code)
