"""Find anything that was written down."""

from dataclasses import dataclass
from datetime import date

from sqlmodel import Session, func, or_, select

from beton.database import plain
from beton.preferences import load_preferences
from beton.tables import (
    Application,
    JournalPage,
    Note,
    PlanItem,
    Resource,
    ReviewAnswer,
    Task,
    Topic,
)

MOST_RESULTS = 50
CONTEXT = 60  # characters shown around a match


@dataclass(frozen=True)
class Result:
    kind: str
    text: str
    link: str
    day: date | None = None


def search(database: Session, words: str) -> list[Result]:
    """The newest matches first, then those of coming days and without a date."""
    disabled = load_preferences().disabled_modules

    def matches(table, *columns):
        """Rows that contain every word, in any order and in any of the columns."""
        for_each_word = (
            or_(*(func.plain(column).contains(word, autoescape=True) for column in columns))
            for word in plain(words).split()
        )
        return database.exec(select(table).where(*for_each_word))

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
            Result("Task", task.title, f"/tasks#task-{task.id}", task.due)
            for task in matches(Task, Task.title)
        ]
    if "jobs" not in disabled:
        columns = (
            Application.company,
            Application.role,
            Application.location,
            Application.contact,
            Application.notes,
        )
        results += [
            Result("Job", f"{job.company} {job.role}", f"/jobs/{job.id}", job.applied_on)
            for job in matches(Application, *columns)
        ]
    if "learning" not in disabled:
        results += [
            Result("Learning", resource.title, "/learning", resource.finished_on)
            for resource in matches(Resource, Resource.title)
        ]
        results += [
            Result("Learning", topic.name, "/learning") for topic in matches(Topic, Topic.name)
        ]
    if "notes" not in disabled:
        results += [
            Result("Note", describe(note, words), f"/notes/{note.id}", note.changed.date())
            for note in matches(Note, Note.title, Note.text)
        ]
    today = date.today()
    results.sort(
        key=lambda result: (result.day is not None and result.day <= today, result.day or date.min),
        reverse=True,
    )
    return results[:MOST_RESULTS]


def describe(note: Note, words: str) -> str:
    return f"{note.title} · {snippet(note.text, words)}" if note.text else note.title


def snippet(text: str, words: str) -> str:
    """The first match with a little text around it."""
    position = min(max(plain(text).find(word), 0) for word in plain(words).split())
    start, end = max(position - CONTEXT, 0), position + len(words) + CONTEXT
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")
