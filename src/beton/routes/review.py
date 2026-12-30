"""The evening review: what today itself doesn't ask, on one page."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, Request, Response
from sqlmodel import select

from beton.database import Database, save_row
from beton.routes.today import CalendarDay, get_plan
from beton.tables import ReviewAnswer
from beton.templating import render

router = APIRouter(prefix="/review")


@router.get("/{day}")
def review(request: Request, database: Database, day: CalendarDay):
    """Your questions, then the next day's plan, unless that day is over too."""
    tomorrow = day + timedelta(days=1)
    plan = get_plan(database, tomorrow) if tomorrow >= date.today() else {}
    answers = database.exec(select(ReviewAnswer).where(ReviewAnswer.day == day))
    return render(
        request,
        "review.html",
        reviewed=day,
        answers={answer.question: answer.text for answer in answers},
        **plan,
    )


@router.put("/{day}/answers")
def write_answer(
    database: Database,
    day: date,
    question: Annotated[str, Form()],
    text: Annotated[str, Form()] = "",
):
    save_row(database, ReviewAnswer(day=day, question=question, text=text))
    return Response(status_code=204)
