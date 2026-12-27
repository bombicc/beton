"""Photos and files that belong to a journal page."""

import shutil
from datetime import date
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlmodel import Session, select

from beton.preferences import data_dir
from beton.tables import Attachment

# Only these are shown in the page. Anything else could contain scripts, so it is downloaded.
PICTURES = {".avif", ".gif", ".jpeg", ".jpg", ".png", ".webp"}


def path_of(attachment: Attachment) -> Path:
    return data_dir() / "files" / attachment.stored_as


def is_picture(attachment: Attachment) -> bool:
    return Path(attachment.stored_as).suffix in PICTURES


def get_attachments(database: Session, day: date) -> list[Attachment]:
    on_day = select(Attachment).where(Attachment.day == day)
    return database.exec(on_day.order_by(Attachment.id)).all()


def keep_file(database: Session, day: date, upload: UploadFile) -> None:
    """Store a file under a name of our own, so its original name can't cause trouble."""
    name = Path(upload.filename).name
    attachment = Attachment(day=day, name=name, stored_as=uuid4().hex + Path(name).suffix.lower())
    path = path_of(attachment)
    path.parent.mkdir(exist_ok=True)
    with path.open("wb") as file:
        shutil.copyfileobj(upload.file, file)
    database.add(attachment)
    database.commit()


def remove_file(database: Session, attachment: Attachment) -> None:
    path = path_of(attachment)
    database.delete(attachment)
    database.commit()
    path.unlink(missing_ok=True)
