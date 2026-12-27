"""Find anything that was written down."""

from dataclasses import dataclass
from datetime import date

from sqlmodel import Session, or_, select

from beton.preferences import load_preferences
from beton.tables import Application, JournalPage, PlanItem, Resource, ReviewAnswer, Task

MOST_RESULTS = 50
CONTEXT = 60  # characters shown around a match


@dataclass(frozen=True)
class Result:
    kind: str
    text: str
    link: str
    day: date | None = None


def search(database: Session, words: str) -> list[Result]:
    """The newest matches first, then the ones without a date."""
    disabled = load_preferences().disabled_modules

    def matches(table, *columns):
        found = or_(*(column.icontains(words, autoescape=True) for column in columns))
        return database.exec(select(table).where(found))

    results = [
        Result("Journal", snippet(page.text, words), f"/day/{page.day}", page.day)
        for page in matches(JournalPage, JournalPage.text)
    ]
    results += [
        Result("Review", snippet(answer.text, words), f"/day/{answer.day}", answer.day)
        for answer in matches(ReviewAnswer, ReviewAnswer.text)
    ]
    results += [
        Result("Plan", item.title, f"/day/{item.day}", item.day)
        for item in matches(PlanItem, PlanItem.title)
    ]
    if "tasks" not in disabled:
        results += [
            Result("Task", task.title, "/tasks", task.due) for task in matches(Task, Task.title)
        ]
    if "jobs" not in disabled:
        columns = (Application.company, Application.role, Application.contact, Application.notes)
        results += [
            Result("Job", f"{job.company} {job.role}", f"/jobs/{job.id}", job.applied_on)
            for job in matches(Application, *columns)
        ]
    if "learning" not in disabled:
        results += [
            Result("Learning", resource.title, "/learning", resource.finished_on)
            for resource in matches(Resource, Resource.title)
        ]
    results.sort(key=lambda result: result.day or date.min, reverse=True)
    return results[:MOST_RESULTS]


def snippet(text: str, words: str) -> str:
    """The match with a little text around it."""
    position = max(text.lower().find(words.lower()), 0)
    start, end = max(position - CONTEXT, 0), position + len(words) + CONTEXT
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")
