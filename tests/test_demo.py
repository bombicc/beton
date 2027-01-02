"""The website with the demo, in the folder demo."""

import re
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).parents[1]
DEMO, TEMPLATES = ROOT / "demo", ROOT / "src" / "beton" / "templates"


@pytest.fixture(autouse=True)
def demo_folder(monkeypatch):
    monkeypatch.syspath_prepend(DEMO)


@pytest.fixture
def year(new_client, tmp_path):
    from journal import fill

    fill(tmp_path, DEMO / "photos")
    return new_client


PAGES = [
    "/", "/tasks", "/jobs", "/learning", "/habits", "/notes", "/photos", "/goals", "/insights",
    "/settings", "/look-back/", f"/look-back/{date.today().year}",
]  # fmt: skip


@pytest.mark.parametrize("page", PAGES)
def test_every_page_opens(year, page):
    assert year.get(page).status_code == 200


def test_today_has_what_the_website_talks_about(year):
    today = year.get("/").text
    assert "Gym" in today
    assert 'class="wall' in today  # its squares fly in from the first screen
    assert re.search(r'class="square[ "]', today)


def test_on_a_phone_the_demo_starts_with_one_week(new_client, tmp_path):
    from journal import fill

    fill(tmp_path, DEMO / "photos", view="week")
    page = new_client.get("/").text
    assert 'class="week"' in page
    assert page.count('class="square') == 7


@pytest.mark.parametrize("day", ["2027-01-01", "2028-02-29", "2027-03-31", "2026-12-31"])
def test_the_year_can_end_on_any_day(tmp_path, monkeypatch, day):
    import journal
    from sqlmodel import Session, select

    from beton import tables
    from beton.database import open_database

    class Day(date):
        @classmethod
        def today(cls):
            return date.fromisoformat(day)

    monkeypatch.setattr(journal, "date", Day)
    journal.fill(tmp_path / "journal", DEMO / "photos")
    with Session(open_database(tmp_path / "journal")) as database:
        jobs = database.exec(select(tables.Application)).all()
        texts = database.exec(select(tables.JournalPage.text)).all()
    meetings = [job.interview for job in jobs if job.interview]
    assert meetings
    assert all(meeting.weekday() < 5 for meeting in meetings)
    assert not any((meeting.month, meeting.day) == (1, 1) for meeting in meetings)
    assert max(texts.count(text) for text in texts) < 10


def test_every_link_stays_in_the_demo(monkeypatch):
    monkeypatch.setitem(sys.modules, "js", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "pyodide", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "pyodide.ffi", SimpleNamespace(to_js=None))
    from server import LINK

    for template in TEMPLATES.glob("*.html"):
        for link in re.findall(rb'[a-z-]+="/[^/][^"]*|url\(/', template.read_bytes()):
            assert LINK.search(link) or link == b"url(/", f"{template.name}: {link}"
    assert (
        LINK.sub(rb"\1/app/", b'<a data-move="/plan/1/move">')
        == b'<a data-move="/app/plan/1/move">'
    )
    assert LINK.sub(rb"\1/app/", b"I wrote url(/x") == b"I wrote url(/x"


def test_the_website_is_complete(tmp_path, monkeypatch):
    import build

    site = tmp_path / "site" / "beton"
    monkeypatch.setattr(build, "SITE", site)
    build.main()
    text = "".join(
        file.read_text("utf-8") for file in site.glob("*.*") if file.suffix not in {".zip", ".png"}
    )
    for name in re.findall(
        r'(?:href|src|from|import|register\(|fetch\()[ =]?"(?:\./)?([\w/.-]+\.\w+)"', text
    ):
        assert (site / name).exists(), name
    for file in DEMO.glob("*.*"):
        if file.suffix in {".html", ".css", ".js", ".svg"}:
            assert (site / file.name).exists(), file.name
    assert (site / "preview.png").exists()
    packed = ZipFile(site / "beton.zip").namelist()
    assert "data/previews/coffee0-800.webp" in packed  # a phone is slow at making them
    assert {"server.py", "journal.py", "beton/app.py", "fastapi/__init__.py"} <= set(packed)
