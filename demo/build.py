"""Builds the website with the demo into the folder site, ready for GitHub Pages."""

import json
import re
import shutil
from importlib import metadata
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from beton.files import SMALL, convert

HERE = Path(__file__).parent
BETON = HERE.parent / "src" / "beton"
SITE = HERE.parent / "site" / "beton"  # GitHub Pages serves it at /beton/
APP = "/beton/app/"
PAGE = [
    "index.html",
    "404.html",
    "first.css",
    "first.js",
    "icon.svg",
    "name.js",
    "wall.js",
    "clock.js",
    "sw.js",
    "worker.js",
]
# Not in Pyodide, or only in an old version
PACKAGES = ["fastapi", "starlette", "opentelemetry-api", "sqlmodel", "python-multipart"]
# Addresses in Beton's own scripts and styles, like "/tasks", url(/static/...) or assign("/")
LOOK = {".css", ".js", ".svg"}  # what the demo keeps for when there is no connection
ADDRESS = re.compile(r"""(?<=["`(])/(?=[a-z][\w-]*[/"`])|(?<=assign\(")/""")


def main() -> None:
    shutil.rmtree(SITE.parent, ignore_errors=True)
    shutil.copytree(BETON / "static", SITE / "app" / "static")
    for file in [*SITE.rglob("*.css"), *SITE.glob("app/static/*.js")]:
        file.write_text(ADDRESS.sub(APP, file.read_text("utf-8")), "utf-8")
    static = SITE / "app" / "static"
    look = [file for file in static.rglob("*") if file.suffix in LOOK]
    look = [file.relative_to(static).as_posix() for file in look]
    (static / "look.json").write_text(json.dumps(look))
    with (static / "css" / "base.css").open("a") as style:
        # The demo is often shown smaller, and then Firefox leaves out thinner lines
        style.write("\n.tick i { border-width: 2px; }\n")
    for name in PAGE:
        shutil.copy(HERE / name, SITE / name)
    shutil.copy(HERE.parent / "docs" / "preview.png", SITE)  # for shared links
    with ZipFile(SITE / "beton.zip", "w", ZIP_DEFLATED) as archive:
        for package in PACKAGES:
            for file in metadata.files(package):
                if file.parts[0] != ".." and "__pycache__" not in file.parts:
                    archive.write(file.locate(), file)
        for folder in (BETON, HERE / "photos"):
            for file in folder.rglob("*"):
                inside = file.relative_to(folder)
                # the browser gets the static files by itself, only the arrow is drawn in Python
                for_browser = "static" in inside.parts and "cursors" not in inside.parts
                if file.is_file() and "__pycache__" not in inside.parts and not for_browser:
                    archive.write(file, Path(folder.name, inside))
        for name in ("journal.py", "server.py"):
            archive.write(HERE / name, name)
        # Made here, because on a phone Python would need seconds for them
        with TemporaryDirectory() as folder:
            for photo in (HERE / "photos").glob("*.jpg"):
                small = Path(folder, f"coffee{photo.stem}-{SMALL}.webp")
                convert(photo, small, shortest=SMALL)
                archive.write(small, f"data/previews/{small.name}")


if __name__ == "__main__":
    main()
