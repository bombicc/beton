"""Everything the user can configure, stored in one readable file."""

import json
import os
from pathlib import Path
from typing import Literal

from platformdirs import user_data_path
from pydantic import BaseModel, Field, ValidationError


class Appearance(BaseModel):
    theme: Literal["system", "light", "dark"] = "system"
    colour: Literal["cobalt", "rust", "moss"] = "cobalt"
    examples: bool = False
    start: bool = True
    idle: int = Field(5, ge=0)  # minutes until the start screen comes back, 0 for never


class Preferences(Appearance):
    disabled_modules: set[str] = set()
    habits: list[str] = ["Read", "Exercise"]
    questions: list[str] = ["What went well?", "What was hard?", "What did you learn?"]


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


def keep_broken_file() -> None:
    """After a typing mistake in the file, your settings are still in settings.broken.json."""
    try:
        if not is_first_start():
            json.loads(settings_file().read_bytes())
    except ValueError:
        settings_file().replace(settings_file().with_suffix(".broken.json"))
