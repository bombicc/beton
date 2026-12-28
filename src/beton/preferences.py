"""Everything the user can configure, stored in one readable file."""

import json
import os
from pathlib import Path
from threading import Lock
from typing import Literal

from platformdirs import user_data_path
from pydantic import BaseModel, Field, ValidationError


class Choices(BaseModel):
    """Everything on the settings screen that is one switch or one choice."""

    theme: Literal["system", "light", "dark"] = "system"
    colour: Literal["cobalt", "rust", "moss", "own"] = "cobalt"
    own_colour: str = Field("#8a2be2", pattern=r"^#[0-9a-f]{6}$")
    size: Literal["normal", "large", "larger"] = "normal"
    clock: Literal["24", "12"] = "24"
    examples: bool = False

    mood: bool = True
    energy: bool = True
    sleep: bool = True
    good_sleep: int = Field(7, ge=1, le=24)  # hours
    full_day: int = Field(5, ge=1, le=99)  # finished things that make a day darkest

    review_plan: bool = True
    review_habits: bool = True
    review_questions: bool = True
    review_tomorrow: bool = True

    start: bool = True
    idle: int = Field(5, ge=0)  # minutes until the start screen comes back, 0 for never


class Preferences(Choices):
    view: Literal["week", "month", "year"] = "month"  # how you left the calendar
    disabled_modules: set[str] = set()
    order: list[str] = []  # of the modules in the menu
    habits: list[str] = ["Read", "Exercise"]
    questions: list[str] = ["What went well?", "What was hard?", "What did you learn?"]

    @property
    def ratings(self) -> list[str]:
        return [name for name in ("mood", "energy", "sleep") if getattr(self, name)]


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
    if is_first_start():
        return Preferences()
    return read_preferences(settings_file().read_bytes())


def read_preferences(text: bytes) -> Preferences:
    """Read saved settings, with the default for any that are not valid."""
    try:
        values = json.loads(text)
        return Preferences.model_validate(values)
    except ValidationError as error:
        if not isinstance(values, dict):
            return Preferences()
        wrong = {problem["loc"][0] for problem in error.errors()}
        return Preferences(**{key: value for key, value in values.items() if key not in wrong})
    except ValueError:  # not even JSON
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


def keep_broken_file() -> None:
    """After a typing mistake in the file, your settings are still in settings.broken.json."""
    try:
        if not is_first_start():
            json.loads(settings_file().read_bytes())
    except ValueError:
        settings_file().replace(settings_file().with_suffix(".broken.json"))
