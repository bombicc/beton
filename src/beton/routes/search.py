"""The search page. Words are sent in the request body to stay out of the browser history."""

from typing import Annotated

from fastapi import APIRouter, Form, Request

from beton.database import Database
from beton.search import MOST_RESULTS, search
from beton.templating import render

router = APIRouter(prefix="/search")


@router.get("")
def search_page(request: Request):
    return render(request, "search.html", results=[], words="")


@router.post("")
def find_words(request: Request, database: Database, words: Annotated[str, Form()] = ""):
    words = words.strip()
    results = search(database, words) if words else []
    limit = MOST_RESULTS if len(results) == MOST_RESULTS else None
    return render(request, "results.html", results=results, words=words, limit=limit)
