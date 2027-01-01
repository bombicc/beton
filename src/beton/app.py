"""The web application."""

import logging
import mimetypes
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DatabaseError, OperationalError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from beton.backups import get_copies
from beton.modules import only_if_enabled
from beton.preferences import data_dir
from beton.routes import (
    attachments,
    export,
    goals,
    guide,
    habits,
    insights,
    jobs,
    learning,
    lists,
    look_back,
    notes,
    photos,
    review,
    search,
    settings,
    tasks,
    today,
    welcome,
)
from beton.templating import render

mimetypes.add_type("text/javascript", ".js")  # some Windows computers call it plain text

app = FastAPI(title="Beton", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
app.include_router(today.router)
app.include_router(attachments.router)
app.include_router(search.router)
app.include_router(export.router)
app.include_router(insights.router)
app.include_router(look_back.router)
app.include_router(review.router)
app.include_router(settings.router)
app.include_router(guide.router)
app.include_router(lists.router)
app.include_router(welcome.router)
app.include_router(goals.router, prefix="/goals", dependencies=[only_if_enabled("goals")])
app.include_router(habits.router, prefix="/habits", dependencies=[only_if_enabled("habits")])
app.include_router(jobs.router, prefix="/jobs", dependencies=[only_if_enabled("jobs")])
app.include_router(learning.router, prefix="/learning", dependencies=[only_if_enabled("learning")])
app.include_router(notes.router, prefix="/notes", dependencies=[only_if_enabled("notes")])
app.include_router(photos.router, prefix="/photos", dependencies=[only_if_enabled("photos")])
app.include_router(tasks.router, prefix="/tasks", dependencies=[only_if_enabled("tasks")])


@app.middleware("http")
async def block_other_websites(request: Request, call_next):
    """Refuse changes sent by other sites open in the same browser."""
    own_origin = f"{request.url.scheme}://{request.url.netloc}"
    if request.method != "GET" and request.headers.get("origin") != own_origin:
        return PlainTextResponse("This request came from another site.", status_code=403)
    return await call_next(request)


@app.middleware("http")
async def always_show_the_latest(request: Request, call_next):
    """Stop the browser from using old copies of pages, styles and photos.

    After an import, another photo can have the same address.
    """
    response = await call_next(request)
    if request.url.path.startswith(("/static/", "/files/")):
        response.headers["Cache-Control"] = "no-cache"  # keep a copy, but ask if it is current
    else:
        response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.exception_handler(404)
async def not_found(request: Request, _error: Exception) -> HTMLResponse:
    return render(request, "not_found.html", status_code=404)


@app.exception_handler(DatabaseError)
@app.exception_handler(OSError)
async def cannot_open_journal(request: Request, error: Exception):
    """The journal is damaged, its folder is locked or the disk is full."""
    logging.getLogger(__name__).error("%s", getattr(error, "orig", error))
    if request.method == "GET":
        found = {"copies": get_copies(data_dir()), "data_dir": data_dir()}
        return render(request, "unreadable.html", status_code=500, **found)
    reason = "Beton can't write in its folder. Is the disk full, or the folder locked?"
    if isinstance(error, DatabaseError) and not isinstance(error, OperationalError):
        reason = "Your journal can't be opened. Another tab with Beton shows what you can do."
    return PlainTextResponse(f"Not saved yet. {reason} Keep this page open.", status_code=507)


@app.exception_handler(RequestValidationError)
async def wrong_address(request: Request, error: RequestValidationError):
    """An address like /day/2026-02-30 is a page that doesn't exist."""
    if request.method == "GET":
        return await not_found(request, error)
    return await request_validation_exception_handler(request, error)
