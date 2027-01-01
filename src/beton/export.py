"""The whole journal in one zip: writing it, and putting it back."""

import json
import logging
import re
import shutil
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import IO
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from sqlmodel import Session, SQLModel

from beton.files import delete_file, files_dir, new_name, path_of
from beton.preferences import (
    Preferences,
    data_dir,
    load_preferences,
    read_preferences,
    settings_file,
)
from beton.tables import Attachment
from beton.upgrade import upgrade_export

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
            settings = f"{folder}settings.json"
            if settings in archive.namelist():
                preferences = read_preferences(read_text(archive, settings))
            else:  # the first exports had none
                preferences = load_preferences()
            replace_journal(database, archive, tables, files, preferences, skip_missing)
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
    upgrade_export(tables)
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
        raise FilesMissing(describe("Some files are missing from this zip", missing))
    tables["attachment"] = attachments
    return files


def describe(problem: str, names: list[str]) -> str:
    return f"{problem}, so nothing was changed yet: {', '.join(names[:3])}" + (
        ", …" if len(names) > 3 else ""
    )


def replace_journal(
    database: Session,
    archive: ZipFile,
    tables: Rows,
    files: dict[Path, ZipInfo],
    preferences: Preferences,
    skip_damaged: bool,
) -> None:
    """Nothing that exists is touched until the new rows are saved, all in one go."""
    files_dir().mkdir(exist_ok=True)
    make_sure_it_fits(files)
    copies = data_dir() / "backups"
    copies.mkdir(exist_ok=True)
    safety_copy = copies / f"before-import-{datetime.now():%Y-%m-%d-%H%M%S-%f}.zip"
    settings = settings_file().with_suffix(".new")
    written, damaged = [safety_copy, settings], []
    try:
        for path, entry in files.items():
            written.append(path)
            try:
                with archive.open(entry) as source, path.open("wb") as target:
                    shutil.copyfileobj(source, target)
            except BadZipFile:
                path.unlink(missing_ok=True)
                damaged.append(path.name)
        if damaged:
            rows = tables["attachment"]
            names = [row["name"] for row in rows if row["stored_as"] in damaged]
            if not skip_damaged:
                raise FilesMissing(describe("Some files in this zip are damaged", names))
            tables["attachment"] = [row for row in rows if row["stored_as"] not in damaged]
        connection = database.connection()
        connection.exec_driver_sql("BEGIN IMMEDIATE")  # from here on, other tabs wait to save
        settings.write_text(preferences.model_dump_json(indent=2), encoding="utf-8")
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
    # The import is done, so a file that stays behind is no problem.
    for row in old["attachment"]:
        with suppress(OSError):
            delete_file(Attachment(**row))
    for path in get_safety_copies()[:-SAFETY_COPIES_KEPT]:
        with suppress(OSError):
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
