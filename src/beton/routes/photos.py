"""All photos from the journal in one place."""

from itertools import groupby

from fastapi import APIRouter, Request

from beton.database import Database
from beton.files import get_pictures
from beton.templating import render

router = APIRouter()


@router.get("")
def show_photos(request: Request, database: Database):
    pictures = get_pictures(database)
    count, days = len(pictures), len({picture.day for picture in pictures})
    words = f"photo{'s' * (count != 1)} on {days} day{'s' * (days != 1)}"
    months = groupby(pictures, key=lambda picture: picture.day.replace(day=1))
    return render(
        request,
        "photos.html",
        summary=(count, words) if pictures else ("", "No photos yet"),
        months=[(month, list(group)) for month, group in months],
    )
