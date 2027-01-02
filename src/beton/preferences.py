"""Everything the user can configure, stored in one readable file."""

import json
import os
from pathlib import Path
from threading import Lock
from typing import Literal

from platformdirs import user_data_path
from pydantic import BaseModel, Field, ValidationError

from beton.upgrade import upgrade_settings

# The pages as the welcome page offers them
FIRST_ORDER = ["tasks", "habits", "notes", "photos", "goals", "jobs", "learning"]


class Choices(BaseModel):
    """Everything that is one switch or one choice."""

    theme: Literal["system", "light", "dark"] = "system"
    colour: Literal["cobalt", "rust", "moss", "own"] = "cobalt"
    own_colour: str = Field("#8a2be2", pattern=r"^#[0-9a-f]{6}$")
    size: Literal["normal", "large", "larger"] = "normal"
    clock: Literal["24", "12"] = "24"
    examples: bool = False

    review: bool = True
    start: bool = True
    idle: int = Field(5, ge=0)  # minutes until the start screen comes back, 0 for never


View = Literal["week", "month", "year"]


class Preferences(Choices):
    view: View = "month"  # how you left the calendar
    phone_view: View = "week"  # a month is a lot on a small screen
    disabled_modules: set[str] = {"jobs", "learning"}  # not everybody needs these
    order: list[str] = []  # of the modules in the menu
    habits: list[str] = ["Read", "Exercise"]
    sleep: bool = True
    good_sleep: float = Field(7, ge=1, le=24)  # hours
    ratings: list[str] = ["Mood", "Energy"]
    questions: list[str] = ["What went well?", "What was hard?", "What did you learn?"]


changing = Lock()


def data_dir() -> Path:
    """The journal's folder, kept outside the code so it is never committed."""
    custom = os.environ.get("BETON_DATA_DIR")
    return Path(custom) if custom else user_data_path("Beton")


def settings_file() -> Path:
    return data_dir() / "settings.json"


def is_first_start() -> bool:
    return not settings_file().exists()


def load_preferences() -> Preferences:
    if is_first_start():  # nothing is in the menu until you tick it
        return Preferences(order=FIRST_ORDER, disabled_modules=set(FIRST_ORDER))
    return read_preferences(settings_file().read_bytes())


def read_preferences(text: bytes) -> Preferences:
    """Read saved settings, with the default for any that are not valid."""
    try:
        values = upgrade_settings(dict(json.loads(text)))
        return Preferences.model_validate(values)
    except ValidationError as error:
        wrong = {problem["loc"][0] for problem in error.errors()}
        return Preferences(**{key: value for key, value in values.items() if key not in wrong})
    except (TypeError, ValueError):  # not settings at all
        return Preferences()


def save_preferences(preferences: Preferences) -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    keep_broken_file()
    new = settings_file().with_suffix(".new")
    new.write_text(preferences.model_dump_json(indent=2), encoding="utf-8")
    new.replace(settings_file())  # in one go, so nobody reads half a file


def change_preferences(**changes) -> Preferences:
    """Change some settings and keep the rest, also when two changes come at once."""
    with changing:
        preferences = load_preferences().model_copy(update=changes)
        save_preferences(preferences)
    return preferences


def are_settings_broken() -> bool:
    try:
        if not is_first_start():
            values = dict(json.loads(settings_file().read_bytes()))
            Preferences.model_validate(upgrade_settings(values))
    except (TypeError, ValueError):
        return True
    return False


def keep_broken_file() -> None:
    """After a typing mistake in the file, your settings are still in settings.broken.json."""
    if are_settings_broken():
        settings_file().replace(settings_file().with_suffix(".broken.json"))
