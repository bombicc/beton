"""The whole journal in one zip: writing it, and putting it back."""

import json
import logging
import re
import shutil
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import IO
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from pydantic import ValidationError
from sqlmodel import Session, SQLModel

from beton.files import files_dir, new_name, path_of
from beton.preferences import Preferences, data_dir, load_preferences, settings_file
from beton.tables import Attachment

SAFETY_COPIES_KEPT = 5
LONGEST_TEXT = 200_000_000  # bytes, more than a lifetime of writing
STORED_FILE = re.compile(r"(.*files/\d{4}-\d\d-\d\d/\d+)-")

Rows = dict[str, list[dict]]  # by the name of their table


class CannotImport(Exception):
    """Says why in words for the user. The journal is still as it was."""


class FilesMissing(CannotImport):
    """The rest of the export is fine, so the user may go on without these files."""


def read_tables(database: Session) -> Rows:
    connection = database.connection()
    return {
        name: [dict(row) for row in connection.execute(table.select()).mappings()]
        for name, table in SQLModel.metadata.tables.items()
    }


def write_export(target: Path, tables: Rows) -> None:
    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        text = json.dumps(tables, default=str, ensure_ascii=False, indent=2)
        archive.writestr("journal.json", text)
        archive.writestr("settings.json", load_preferences().model_dump_json(indent=2))
        for row in tables["attachment"]:
            path = path_of(Attachment(**row))
            if path.exists():
                # Photos can't get any smaller, and without trying it is much faster.
                name = f"files/{row['day']}/{row['id']}-{row['name']}"
                archive.write(path, name, ZIP_STORED)


def import_export(database: Session, upload: IO[bytes], skip_missing: bool = False) -> None:
    """Replace the whole journal with an export. If anything is wrong, nothing changes."""
    try:
        with ZipFile(upload) as archive:
            # A Mac may have unpacked the export and packed it again, inside a folder.
            [journal] = [name for name in archive.namelist() if Path(name).name == "journal.json"]
            folder = journal.removesuffix("journal.json")
            tables = read_rows(read_text(archive, journal))
            files = match_files(archive, folder, tables, skip_missing)
            preferences = read_preferences(archive, f"{folder}settings.json")
            replace_journal(database, archive, tables, files, preferences)
    except CannotImport:
        raise
    except Exception as error:
        logging.getLogger(__name__).warning("Import failed: %r", error)
        raise CannotImport(
            "This didn't work, so nothing was changed. Choose the whole zip that Export made."
        ) from error


def read_text(archive: ZipFile, name: str) -> bytes:
    if archive.getinfo(name).file_size > LONGEST_TEXT:
        raise ValueError(f"{name} is too large")
    return archive.read(name)


def read_rows(text: bytes) -> Rows:
    """Check every value. What an older Beton didn't know yet gets its default."""
    tables = json.loads(text)
    if "journalpage" not in tables:
        raise ValueError("not a journal")
    models = {model.__tablename__: model for model in SQLModel.__subclasses__()}
    for name, rows in tables.items():
        if name not in models or any(row.keys() - models[name].model_fields for row in rows):
            raise CannotImport(
                "This export comes from a newer Beton. Update Beton, then import it again. "
                "Nothing was changed."
            )
    return {
        name: [model.model_validate(row).model_dump() for row in tables.get(name, [])]
        for name, model in models.items()
    }


def match_files(
    archive: ZipFile, folder: str, tables: Rows, skip_missing: bool
) -> dict[Path, ZipInfo]:
    """Find each attachment's file and decide where it goes. The zip has no say in that."""
    # Only the start of a name counts: packing again can change its accents.
    found = {
        match[1]: entry
        for entry in archive.infolist()
        if (match := STORED_FILE.match(entry.filename))
    }
    files, attachments, missing = {}, [], []
    for row in tables["attachment"]:
        name = Path(row["name"]).name
        entry = found.get(f"{folder}files/{row['day']}/{row['id']}")
        if entry is None:
            missing.append(name)
            continue
        row |= {"name": name, "stored_as": new_name(name)}
        files[path_of(Attachment(**row))] = entry
        attachments.append(row)
    if missing and not skip_missing:
        names = ", ".join(missing[:3]) + (", …" if len(missing) > 3 else "")
        raise FilesMissing(
            f"Some files are missing from this zip, so nothing was changed yet: {names}"
        )
    tables["attachment"] = attachments
    return files


def read_preferences(archive: ZipFile, name: str) -> Preferences:
    """The exported settings, with the default for any that are not valid."""
    if name not in archive.namelist():  # the first exports had none
        return load_preferences()
    try:
        values = json.loads(read_text(archive, name))
        return Preferences.model_validate(values)
    except ValidationError as error:
        wrong = {problem["loc"][0] for problem in error.errors() if problem["loc"]}
        valid = {key: value for key, value in dict(values).items() if key not in wrong}
        return Preferences.model_validate(valid)


def replace_journal(
    database: Session,
    archive: ZipFile,
    tables: Rows,
    files: dict[Path, ZipInfo],
    preferences: Preferences,
) -> None:
    """Nothing that exists is touched until the new rows are saved, all in one go."""
    files_dir().mkdir(exist_ok=True)
    make_sure_it_fits(files)
    copies = data_dir() / "backups"
    copies.mkdir(exist_ok=True)
    safety_copy = copies / f"before-import-{datetime.now():%Y-%m-%d-%H%M%S-%f}.zip"
    settings = settings_file().with_suffix(".new")
    written = [safety_copy, settings]
    try:
        for path, entry in files.items():
            with archive.open(entry) as source, path.open("wb") as target:
                written.append(path)
                shutil.copyfileobj(source, target)
        connection = database.connection()
        connection.exec_driver_sql("BEGIN IMMEDIATE")  # from here on, other tabs wait to save
        settings.write_text(preferences.model_dump_json(indent=2))
        old = read_tables(database)
        write_export(safety_copy, old)
        for name, table in SQLModel.metadata.tables.items():
            connection.execute(table.delete())
            if tables[name]:
                connection.execute(table.insert(), tables[name])
        database.commit()
    except BaseException:
        database.rollback()
        for path in written:
            path.unlink(missing_ok=True)
        raise
    settings.replace(settings_file())
    old_files = [path_of(Attachment(**row)) for row in old["attachment"]]
    for path in (*old_files, *get_safety_copies()[:-SAFETY_COPIES_KEPT]):
        with suppress(OSError):  # the import is done, so a file that stays behind is no problem
            path.unlink()


def make_sure_it_fits(files: dict[Path, ZipInfo]) -> None:
    """There must be room for the new files, and for the safety copy of the old ones."""
    new = sum(entry.file_size for entry in files.values())
    old = sum(path.stat().st_size for path in files_dir().iterdir())
    if new + old > shutil.disk_usage(data_dir()).free:
        raise CannotImport("There isn't enough free space for these files. Nothing was changed.")


def get_safety_copies() -> list[Path]:
    """What the journal was before each import, oldest first."""
    return sorted((data_dir() / "backups").glob("before-import-*.zip"))
