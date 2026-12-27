"""The features that can be switched on and off."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Module:
    id: str  # also its address: /jobs
    name: str
    summary: str


MODULES = [
    Module("tasks", "Tasks", "Things to do, with due dates and a place in your day."),
    Module("jobs", "Jobs", "Every application, its stage and what to do next."),
    Module("learning", "Learning", "Topics, courses and books, and the hours you put in."),
    Module("habits", "Habits", "Daily habits, plus how you slept and felt."),
]
