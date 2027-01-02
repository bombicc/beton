"""Find anything that was written down."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from itertools import islice
from urllib.parse import quote

from sqlmodel import Session, func, or_, select

from beton.database import plain
from beton.files import is_picture
from beton.goals import goal_progress
from beton.preferences import load_preferences
from beton.tables import (
    Application,
    Attachment,
    JournalPage,
    Note,
    PlanItem,
    Resource,
    ReviewAnswer,
    Task,
    Topic,
)

MOST_RESULTS = 50
# Everything else comes before these
ORDER = {"Journal": 1, "Review": 1, "Plan": 2, "Photo": 3, "File": 3}
CONTEXT = 60  # characters shown around a match
MOST_MATCHES = 200  # of one word in one text, to find where the words are together


@dataclass(frozen=True)
class Result:
    kind: str
    text: str
    link: str
    day: date | None = None


def search(database: Session, words: str) -> list[Result]:
    """Whole words first. Then things you keep, what you wrote, and plans. The newest come first.

    Each links to its exact place. "#found" is the text field with the words, see app.js.
    """
    if not plain(words).split():
        return []
    preferences, today = load_preferences(), date.today()
    disabled = preferences.disabled_modules
    every_word = plain(words).split()

    def matches(table, *columns):
        """Rows that contain every word, in any order and in any of the columns."""
        for_each_word = (
            or_(*(func.plain(column).contains(word, autoescape=True) for column in columns))
            for word in every_word
        )
        return database.exec(select(table).where(*for_each_word))

    results = [
        Result("Journal", snippet(page.text, words), f"/day/{page.day}#found", page.day)
        for page in matches(JournalPage, JournalPage.text)
    ]
    results += [
        Result("Review", snippet(answer.text, words), answer_link(answer), answer.day)
        for answer in matches(ReviewAnswer, ReviewAnswer.text)
    ]
    results += [
        Result("Plan", item.title, f"/day/{item.day}#item-{item.id}", item.day)
        for item in once_each(matches(PlanItem, PlanItem.title), today)
    ]
    if "tasks" not in disabled:
        results += [
            Result("Task", task.title, f"/tasks#task-{task.id}", task.done_on or task.due)
            for task in matches(Task, Task.title)
        ]
    if "jobs" not in disabled:
        columns = (
            Application.company,
            Application.role,
            Application.location,
            Application.salary,
            Application.contact,
            Application.cv,
            Application.link,
            Application.notes,
        )
        results += [
            Result("Job", describe_job(job, words), f"/jobs/{job.id}#found", job.applied_on)
            for job in matches(Application, *columns)
        ]
    if "learning" not in disabled:
        results += [
            Result(
                "Learning",
                resource.title,
                f"/learning#resource-{resource.id}",
                resource.finished_on,
            )
            for resource in matches(Resource, Resource.title)
        ]
        results += [
            Result("Learning", topic.name, f"/learning#topic-{topic.id}")
            for topic in matches(Topic, Topic.name)
        ]
    if "notes" not in disabled:
        results += [
            Result("Note", describe(note, words), f"/notes/{note.id}#found", note.changed.date())
            for note in matches(Note, Note.title, Note.text)
        ]
    if "goals" not in disabled:
        results += [
            Result("Goal", each.title, f"/goals#row-{each.goal.id}")
            for each in goal_progress(database)
            if all(word in plain(each.title) for word in every_word)
        ]
    if "habits" not in disabled:
        results += [
            Result("Habit", name, f"/habits#strip-{quote(name)}")
            for name in preferences.habits + preferences.ratings
            if all(word in plain(name) for word in every_word)
        ]
    results += [
        Result(
            "Photo" if is_picture(attachment) else "File",
            attachment.name,
            f"/day/{attachment.day}#file-{attachment.id}",
            attachment.day,
        )
        for attachment in matches(Attachment, Attachment.name)
    ]
    results.sort(
        key=lambda result: (
            not all(has_word(result.text, word) for word in every_word),
            ORDER.get(result.kind, 0),
            result.day is None or result.day > today,
            -(result.day or date.min).toordinal(),
        )
    )
    return results


def once_each(items: Iterable[PlanItem], today: date) -> list[PlanItem]:
    """What you do again and again only once: the last time, or else the next."""
    found = {}
    for item in sorted(items, key=lambda item: item.day):
        if item.day <= today or item.title not in found:
            found[item.title] = item
    return list(found.values())


def answer_link(answer: ReviewAnswer) -> str:
    return f"/day/{answer.day}#answer-{quote(answer.question)}"


def describe(note: Note, words: str) -> str:
    title = note.title or "Untitled"
    return f"{title} · {snippet(note.text, words)}" if note.text else title


def describe_job(job: Application, words: str) -> str:
    """The company and role, and where else the words are."""
    name = f"{job.company} {job.role}".strip()
    for has in (has_word, lambda text, part: part in plain(text)):
        missing = [word for word in plain(words).split() if not has(name, word)]
        for text in (job.location, job.salary, job.contact, job.cv, job.link, job.notes):
            if any(has(text, word) for word in missing):
                return f"{name} · {snippet(text, ' '.join(missing))}"
    return name


def has_word(text: str, word: str) -> bool:
    """Whether a word stands on its own: "ana" is in "Lunch with Ana", but not in "Analyst"."""
    return bool(re.search(rf"\b{re.escape(word)}\b", plain(text)))


def snippet(text: str, words: str) -> str:
    """The match with a little text around it."""
    position = find_together(plain(text), plain(words).split())
    start, end = max(position - CONTEXT, 0), position + len(words) + CONTEXT
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")


def find_together(text: str, words: list[str]) -> int:
    """Where most of the words are close to each other, whole words first."""
    found = sorted(
        (match.start(), word)
        for word in set(words)
        for match in islice(re.finditer(re.escape(word), text), MOST_MATCHES)
    )

    def words_near(start: int) -> tuple[int, int]:
        near = [(place, word) for place, word in found if start <= place < start + CONTEXT]
        whole = {
            word
            for place, word in near
            if has_word(text[max(place - 1, 0) : place + len(word) + 1], word)
        }
        return len({word for _, word in near}), len(whole)

    return max((place for place, _ in found), key=words_near, default=0)
