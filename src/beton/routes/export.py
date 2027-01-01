"""Download everything in one zip, and put it back."""

from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from beton.backups import get_copies
from beton.database import Database, go_back
from beton.export import CannotImport, FilesMissing, import_export, read_tables, write_export
from beton.preferences import data_dir
from beton.templating import render

router = APIRouter()


@router.get("/export")
def export(database: Database):
    database.connection().exec_driver_sql("BEGIN")  # read every table at the same moment
    tables = read_tables(database)
    database.rollback()
    with NamedTemporaryFile(suffix=".zip", delete=False) as target:
        write_export(Path(target.name), tables)
    return FileResponse(
        target.name,
        filename=f"beton-{date.today()}.zip",
        background=BackgroundTask(Path(target.name).unlink),
    )


@router.post("/import")
def replace_everything(
    request: Request,
    database: Database,
    export: UploadFile,
    skip_missing: Annotated[bool, Form()] = False,
):
    try:
        import_export(database, export.file, skip_missing)
    except CannotImport as reason:
        can_skip = isinstance(reason, FilesMissing)
        return render(request, "import_problem.html", reason=reason, can_skip=can_skip)
    return open_new_journal()


@router.post("/go-back")
def return_to_copy(name: Annotated[str, Form()]):
    if name not in get_copies(data_dir()):
        raise HTTPException(status_code=404)
    go_back(name)
    return open_new_journal()


def open_new_journal():
    return Response(headers={"HX-Redirect": "/", "HX-Trigger": "imported"})
