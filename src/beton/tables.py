"""Everything the journal remembers."""

from datetime import date, datetime, time

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel


class JournalPage(SQLModel, table=True):
    day: date = Field(primary_key=True)
    text: str = ""


class Attachment(SQLModel, table=True):
    """A photo or file on a journal page. The file itself is in the `files` folder."""

    id: int | None = Field(default=None, primary_key=True)
    day: date = Field(index=True)
    name: str
    stored_as: str


class PlanItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    day: date = Field(index=True)
    title: str
    start: time | None = None
    end: time | None = None
    done: bool = False


class Repeat(SQLModel, table=True):
    """What to put into the plan again and again, and how often."""

    id: int | None = Field(default=None, primary_key=True)
    title: str
    start: time | None = None
    end: time | None = None
    every: str  # daily, weekdays or weekly
    since: date


class RepeatDay(SQLModel, table=True):
    """A day that got its plan item from a repeat. Stays when that item is removed."""

    repeat_id: int = Field(primary_key=True)
    day: date = Field(primary_key=True)
    plan_id: int | None = Field(default=None, index=True)


class HabitCheck(SQLModel, table=True):
    day: date = Field(primary_key=True)
    habit: str = Field(primary_key=True)


class Score(SQLModel, table=True):
    """What you gave a day for one of your ratings, like mood."""

    day: date = Field(primary_key=True)
    rating: str = Field(primary_key=True)
    score: int | None = None  # 1 to 5, or None once you cleared it


class Sleep(SQLModel, table=True):
    day: date = Field(primary_key=True)
    hours: float | None = None


class ReviewAnswer(SQLModel, table=True):
    day: date = Field(primary_key=True)
    question: str = Field(primary_key=True)
    text: str = ""


class Task(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    due: date | None = None
    done_on: date | None = None
    plan_id: int | None = None  # the plan item it was put into, if any


class Application(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    company: str
    role: str = ""
    stage: str = "Applied"
    applied_on: date | None = None
    follow_up: date | None = None
    interview: NaiveDatetime | None = None
    link: str = ""
    location: str = ""
    salary: str = ""
    contact: str = ""
    cv: str = ""
    notes: str = ""


class StageChange(SQLModel, table=True):
    """When an application moved to a stage. Makes reply times possible."""

    id: int | None = Field(default=None, primary_key=True)
    application_id: int = Field(index=True)
    stage: str
    day: date


class Topic(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str


class Resource(SQLModel, table=True):
    """A course, book or link that belongs to a topic."""

    id: int | None = Field(default=None, primary_key=True)
    topic_id: int = Field(index=True)
    title: str
    link: str = ""
    progress: int = 0  # percent
    finished_on: date | None = None


class Goal(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str = ""  # only for goals you tick off yourself
    measure: str
    period: str
    target: int = 1
    since: date = Field(default_factory=date.today)  # what you did before doesn't count as reached


class GoalTick(SQLModel, table=True):
    """A day you ticked off a goal of your own, once in each week, month or year."""

    goal_id: int = Field(primary_key=True)
    day: date = Field(primary_key=True)


class Note(SQLModel, table=True):
    """Something that doesn't belong to a day."""

    id: int | None = Field(default=None, primary_key=True)
    title: str
    text: str = ""
    changed: NaiveDatetime = Field(default_factory=datetime.now)


# A removed number never comes back, because another tab may still show what had it.
for table in SQLModel.metadata.tables.values():
    table.dialect_options["sqlite"]["autoincrement"] = "id" in table.c
