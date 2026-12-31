"""The evening review: what today itself doesn't ask, on one page."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, Request, Response

from beton.database import Database, save_row
from beton.preferences import load_preferences
from beton.routes.today import CalendarDay, get_plan, given_answers
from beton.tables import ReviewAnswer
from beton.templating import render

router = APIRouter(prefix="/review")


@router.get("/{day}")
def review(request: Request, database: Database, day: CalendarDay):
    """Your questions, then the next day's plan, unless that day is over too."""
    tomorrow = day + timedelta(days=1)
    plan = get_plan(database, tomorrow) if tomorrow >= date.today() else {}
    answers = {answer.question: answer.text for answer in given_answers(database, day)}
    questions = load_preferences().questions
    return render(
        request,
        "review.html",
        reviewed=day,
        answers=answers,
        removed=[question for question in answers if question not in questions],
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
