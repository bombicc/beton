"""The features that can be switched on and off."""

from dataclasses import dataclass

from fastapi import Depends, HTTPException

from beton.preferences import load_preferences


@dataclass(frozen=True)
class Module:
    id: str  # also its address: /jobs
    name: str
    summary: str
    short: str  # on the welcome page


MODULES = [
    Module(
        "tasks",
        "Tasks",
        "Things to do that don't have a day yet, or have a deadline.",
        "Things to do later",
    ),
    Module(
        "jobs",
        "Jobs",
        "Every application, its stage and what to do next.",
        "Applications and interviews",
    ),
    Module(
        "learning", "Learning", "Topics with their courses, books and links.", "Courses and books"
    ),
    Module(
        "habits",
        "Habits",
        "Daily habits, how you slept, and your own ratings.",
        "Small things, every day",
    ),
    Module("notes", "Notes", "Ideas and lists that don't belong to a day.", "Ideas and lists"),
    Module(
        "photos",
        "Photos",
        "Every photo by month. Days keep their photos when this is off.",
        "Your days in pictures",
    ),
    Module(
        "goals",
        "Goals",
        "What you want to reach. They fill in as you go.",
        "What you want to reach",
    ),
]


def modules_in_order(order: list[str]) -> list[Module]:
    """Your order first, then what you never moved."""
    return sorted(
        MODULES, key=lambda each: order.index(each.id) if each.id in order else len(order)
    )


def only_if_enabled(module_id: str):
    """Hide a module's pages while it is switched off."""

    def check():
        if module_id in load_preferences().disabled_modules:
            raise HTTPException(status_code=404)

    return Depends(check)
