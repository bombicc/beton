"""The evening review: close the day in a few short steps."""

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Form, Request, Response
from sqlmodel import select

from beton.database import Database, save_row
from beton.preferences import load_preferences
from beton.routes.today import get_habits, get_plan
from beton.tables import ReviewAnswer
from beton.templating import render

router = APIRouter(prefix="/review")

TITLES = {
    "plan": "What did you do?",
    "habits": "How was it?",
    "questions": "Look back",
    "tomorrow": "What's next?",
}


@router.get("/{day}/{step}")
def review(
    request: Request,
    database: Database,
    day: date,
    step: Literal["plan", "habits", "questions", "tomorrow"],
):
    steps = available_steps(day)
    position = steps.index(step) if step in steps else 0
    step = steps[position]
    if step == "habits":
        context = {"day": day} | get_habits(database, day)
    elif step == "questions":
        context = {"day": day, "answers": get_answers(database, day)}
    else:
        context = get_plan(database, day if step == "plan" else day + timedelta(days=1))
    return render(
        request,
        "review.html",
        reviewed=day,
        step=step,
        title=TITLES[step],
        number=position + 1,
        count=len(steps),
        back=steps[position - 1] if position else None,
        next=steps[position + 1] if position + 1 < len(steps) else None,
        **context,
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


def available_steps(day: date) -> list[str]:
    """Leave out steps that would be empty, or that plan a day in the past."""
    preferences = load_preferences()
    skipped = set()
    if "habits" in preferences.disabled_modules:
        skipped.add("habits")
    if day + timedelta(days=1) < date.today():
        skipped.add("tomorrow")
    if not preferences.questions:
        skipped.add("questions")
    return [step for step in TITLES if step not in skipped]


def get_answers(database: Database, day: date) -> dict[str, str]:
    answers = database.exec(select(ReviewAnswer).where(ReviewAnswer.day == day))
    return {answer.question: answer.text for answer in answers}
