"""Adding, showing and removing photos and files."""

from datetime import date

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from beton.database import Database, find
from beton.files import get_attachments, get_preview, is_picture, keep_file, path_of, remove_file
from beton.tables import Attachment
from beton.templating import render

router = APIRouter()


@router.post("/day/{day}/files")
def add_files(request: Request, database: Database, day: date, files: list[UploadFile]):
    for upload in files:
        keep_file(database, day, upload)
    return show_attachments(request, database, day)


@router.get("/files/{attachment_id}")
def open_file(database: Database, attachment_id: int):
    attachment = find(database, Attachment, attachment_id)
    path = path_of(attachment)
    if not path.exists():
        raise HTTPException(status_code=404)
    return FileResponse(
        path,
        filename=attachment.name,
        content_disposition_type="inline" if is_picture(attachment) else "attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/files/{attachment_id}/preview")
def show_preview(database: Database, attachment_id: int):
    attachment = find(database, Attachment, attachment_id)
    if not is_picture(attachment) or not path_of(attachment).exists():
        raise HTTPException(status_code=404)
    return FileResponse(get_preview(attachment), headers={"X-Content-Type-Options": "nosniff"})


@router.delete("/files/{attachment_id}")
def remove_attachment(request: Request, database: Database, attachment_id: int):
    attachment = find(database, Attachment, attachment_id)
    day = attachment.day
    remove_file(database, attachment)
    return show_attachments(request, database, day)


def show_attachments(request: Request, database: Database, day: date):
    return render(request, "attachments.html", attachments=get_attachments(database, day))
