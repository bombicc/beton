"""Everything the journal remembers."""

from datetime import date, time

from sqlmodel import Field, SQLModel


class JournalPage(SQLModel, table=True):
    day: date = Field(primary_key=True)
    text: str = ""


class PlanItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    day: date = Field(index=True)
    title: str
    start: time | None = None
    end: time | None = None
    done: bool = False


class HabitCheck(SQLModel, table=True):
    day: date = Field(primary_key=True)
    habit: str = Field(primary_key=True)


class Task(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    due: date | None = None
    done_on: date | None = None
    plan_id: int | None = None  # the plan item it was put into, if any
