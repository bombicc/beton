"""Turn templates into pages."""

from calendar import day_name, month_name
from datetime import date
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from beton.files import is_picture
from beton.links import is_web_link
from beton.modules import MODULES
from beton.preferences import load_preferences

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
templates.env.globals.update(
    today=date.today,
    month_names=month_name,
    day_names=day_name,
    is_picture=is_picture,
    is_web_link=is_web_link,
)


def render(request: Request, template: str, status_code: int = 200, **context) -> HTMLResponse:
    """Render a template with the preferences and modules every page needs."""
    context |= {"preferences": load_preferences(), "modules": MODULES}
    return templates.TemplateResponse(request, template, context, status_code=status_code)
