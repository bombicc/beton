"""Photos and files that belong to a journal page."""

import shutil
import subprocess
from datetime import date
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlmodel import Session, select

from beton.preferences import data_dir
from beton.tables import Attachment

# Only these are shown in the page. Anything else could contain scripts, so it is downloaded.
PICTURES = {".avif", ".gif", ".jpeg", ".jpg", ".png", ".webp"}
IPHONE_PHOTOS = {".heic", ".heif"}  # most browsers can't show these


def files_dir() -> Path:
    return data_dir() / "files"


def path_of(attachment: Attachment) -> Path:
    return files_dir() / attachment.stored_as


def new_name(name: str) -> str:
    """A name of our own to store a file under, so its original name can't cause trouble."""
    return uuid4().hex + Path(name).suffix.lower()


def is_picture(attachment: Attachment) -> bool:
    return Path(attachment.stored_as).suffix in PICTURES


def get_attachments(database: Session, day: date) -> list[Attachment]:
    on_day = select(Attachment).where(Attachment.day == day)
    return database.exec(on_day.order_by(Attachment.id)).all()


def get_pictures(database: Session) -> list[Attachment]:
    """Every picture, newest day first. Leaves out those whose file has gone missing."""
    newest_first = select(Attachment).order_by(Attachment.day.desc(), Attachment.id)
    attachments = database.exec(newest_first)
    return [each for each in attachments if is_picture(each) and path_of(each).exists()]


def keep_file(database: Session, day: date, upload: UploadFile) -> None:
    name = Path(upload.filename).name
    attachment = Attachment(day=day, name=name, stored_as=new_name(name))
    path = path_of(attachment)
    files_dir().mkdir(exist_ok=True)
    with path.open("wb") as file:
        shutil.copyfileobj(upload.file, file)
    if path.suffix in IPHONE_PHOTOS and make_jpeg(path, path.with_suffix(".jpg")):
        path.unlink()
        attachment.name, attachment.stored_as = f"{Path(name).stem}.jpg", f"{path.stem}.jpg"
    database.add(attachment)
    database.commit()


def remove_file(database: Session, attachment: Attachment) -> None:
    database.delete(attachment)
    database.commit()
    delete_file(attachment)


def delete_file(attachment: Attachment) -> None:
    path_of(attachment).unlink(missing_ok=True)
    preview_of(attachment).unlink(missing_ok=True)


def preview_of(attachment: Attachment) -> Path:
    return data_dir() / "previews" / f"{Path(attachment.stored_as).stem}.jpg"


def get_preview(attachment: Attachment) -> Path:
    """A small copy, because a page full of large photos is slow. Made when it is first shown."""
    photo, preview = path_of(attachment), preview_of(attachment)
    if preview.exists():
        return preview
    preview.parent.mkdir(exist_ok=True)
    return preview if make_jpeg(photo, preview, "-Z", "640") else photo


def make_jpeg(photo: Path, jpeg: Path, *options: str) -> bool:
    """Convert a photo with the tool that every Mac has. Says whether that worked."""
    if not shutil.which("sips"):
        return False
    unfinished = jpeg.with_name(new_name(jpeg.name))
    command = ["sips", "-s", "format", "jpeg", *options, photo, "--out", unfinished]
    subprocess.run(command, capture_output=True)
    if not unfinished.exists():
        return False
    unfinished.replace(jpeg)  # in one go, so nobody gets half a picture
    return True
