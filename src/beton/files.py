"""Photos and files that belong to a journal page."""

import shutil
from datetime import date
from functools import cache
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from PIL import ExifTags, Image, ImageOps
from pillow_heif import register_heif_opener
from sqlmodel import Session, select

from beton.preferences import data_dir
from beton.tables import Attachment

# Only these are shown in the page. Anything else could contain scripts, so it is downloaded.
PICTURES = {".avif", ".gif", ".jpeg", ".jpg", ".png", ".webp"}
IPHONE_PHOTOS = {".heic", ".heif"}  # most browsers can't show these
ORIENTATION = ExifTags.Base.Orientation
SMALL = 800  # pixels on the shortest side of a preview
register_heif_opener()
Image.MAX_IMAGE_PIXELS = None  # these are your own photos, and some phones take huge ones


def files_dir() -> Path:
    return data_dir() / "files"


def path_of(attachment: Attachment) -> Path:
    return files_dir() / attachment.stored_as


def new_name(name: str) -> str:
    """A name of our own to store a file under, so its original name can't cause trouble."""
    return uuid4().hex + Path(name).suffix.lower()[:20]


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
    name = Path(upload.filename).name.replace("%22", '"')  # how browsers send a quote
    attachment = Attachment(day=day, name=name, stored_as=new_name(name))
    path = path_of(attachment)
    files_dir().mkdir(exist_ok=True)
    with path.open("wb") as file:
        shutil.copyfileobj(upload.file, file)
    if path.suffix in IPHONE_PHOTOS and convert(path, path.with_suffix(".jpg")):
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
    return data_dir() / "previews" / f"{Path(attachment.stored_as).stem}-{SMALL}.webp"


def get_preview(attachment: Attachment) -> Path:
    """A small copy, because a page full of large photos is slow. Made when it is first shown."""
    photo, preview = path_of(attachment), preview_of(attachment)
    if preview.exists():
        return preview
    preview.parent.mkdir(exist_ok=True)
    preview.with_stem(photo.stem).unlink(missing_ok=True)  # the smaller one from an older Beton
    return preview if convert(photo, preview, shortest=SMALL) else photo


def shape_of(attachment: Attachment) -> float:
    """How wide a picture is for its height, so the page knows its place before it is loaded."""
    return measure(path_of(attachment))


@cache
def measure(photo: Path) -> float:
    try:
        with Image.open(photo) as image:
            width, height = image.size
            # Looking for this in a PNG is slow, and only cameras use it.
            is_turned = image.format != "PNG" and image.getexif().get(ORIENTATION, 1) > 4
    except Exception:  # a damaged or unusual photo can fail in many ways
        return 1
    return round(height / width if is_turned else width / height, 3)


def convert(photo: Path, to: Path, shortest: int | None = None) -> bool:
    """Save a photo in another format, and smaller if asked. Says whether that worked."""
    unfinished = to.with_name(new_name(to.name))
    try:
        with Image.open(photo) as image:
            if shortest:
                image.thumbnail([side * shortest / min(image.size) for side in image.size])
            upright = ImageOps.exif_transpose(image)
            colours = image.info.get("icc_profile")
            upright.save(unfinished, quality=90, exif=upright.getexif(), icc_profile=colours)
    except Exception:  # a damaged or unusual photo can fail in many ways
        return False
    unfinished.replace(to)  # in one go, so nobody gets half a picture
    return True
