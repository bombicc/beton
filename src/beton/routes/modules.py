"""Stand-in page for modules that are not built yet."""

from fastapi import APIRouter, HTTPException, Request

from beton.modules import MODULES
from beton.preferences import load_preferences
from beton.templating import render

router = APIRouter()


@router.get("/{module_id}")
def module_page(request: Request, module_id: str):
    module = next((m for m in MODULES if m.id == module_id), None)
    if module is None or module.id in load_preferences().disabled_modules:
        raise HTTPException(status_code=404)
    return render(request, "module.html", module=module)
