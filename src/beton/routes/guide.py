"""The guide: short answers to "How do I…"."""

from fastapi import APIRouter, Request

from beton.templating import render

router = APIRouter()


@router.get("/guide")
def guide(request: Request):
    return render(request, "guide.html")
