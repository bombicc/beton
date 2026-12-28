"""Everything the user can configure, stored in one readable file."""

import os
from pathlib import Path
from typing import Literal

from platformdirs import user_data_path
from pydantic import BaseModel, Field


class Appearance(BaseModel):
    theme: Literal["system", "light", "dark"] = "system"
    colour: Literal["cobalt", "rust", "moss"] = "cobalt"
    examples: bool = False
    start: bool = True
    idle: int = Field(5, ge=0)  # minutes until the start screen comes back, 0 for never


class Preferences(Appearance):
    disabled_modules: set[str] = set()
    habits: list[str] = ["Read", "Exercise", "Sleep 8 hours"]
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
    return Preferences.model_validate_json(settings_file().read_text())


def save_preferences(preferences: Preferences) -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    settings_file().write_text(preferences.model_dump_json(indent=2))
