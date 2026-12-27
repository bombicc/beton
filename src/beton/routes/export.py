"""Download everything in one zip."""

import json
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import APIRouter
from fastapi.responses import FileResponse
from sqlmodel import SQLModel
from starlette.background import BackgroundTask

from beton.database import Database
from beton.files import path_of
from beton.preferences import load_preferences
from beton.tables import Attachment

router = APIRouter()


@router.get("/export")
def export(database: Database):
    connection = database.connection()
    tables = {
        name: [dict(row) for row in connection.execute(table.select()).mappings()]
        for name, table in SQLModel.metadata.tables.items()
    }
    with (
        NamedTemporaryFile(suffix=".zip", delete=False) as target,
        ZipFile(target, "w", ZIP_DEFLATED) as archive,
    ):
        text = json.dumps(tables, default=str, ensure_ascii=False, indent=2)
        archive.writestr("journal.json", text)
        archive.writestr("settings.json", load_preferences().model_dump_json(indent=2))
        for row in tables["attachment"]:
            path = path_of(Attachment(**row))
            if path.exists():
                archive.write(path, f"files/{row['day']}/{row['id']}-{row['name']}")
    return FileResponse(
        target.name,
        filename=f"beton-{date.today()}.zip",
        background=BackgroundTask(Path(target.name).unlink),
    )
