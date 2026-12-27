"""Everything the user can configure, stored in one readable file."""

import os
from pathlib import Path
from typing import Literal

from platformdirs import user_data_path
from pydantic import BaseModel


class Appearance(BaseModel):
    theme: Literal["system", "light", "dark"] = "system"
    colour: Literal["cobalt", "rust", "moss"] = "cobalt"
    motion: Literal["system", "full", "subtle", "off"] = "system"


class Preferences(Appearance):
    disabled_modules: set[str] = set()
    habits: list[str] = ["Read", "Exercise", "Sleep 8 hours"]
    questions: list[str] = ["What went well?", "What was hard?", "What did you learn?"]


def data_dir() -> Path:
    """The journal's folder, kept outside the code so it is never committed."""
    custom = os.environ.get("BETON_DATA_DIR")
    return Path(custom) if custom else user_data_path("Beton")


def load_preferences() -> Preferences:
    file = data_dir() / "settings.json"
    return Preferences.model_validate_json(file.read_text()) if file.exists() else Preferences()


def save_preferences(preferences: Preferences) -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    (data_dir() / "settings.json").write_text(preferences.model_dump_json(indent=2))
