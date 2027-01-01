"""Journals from an older Beton."""

import json
import sqlite3
from contextlib import closing
from datetime import date
from io import BytesIO
from zipfile import ZipFile

from sqlmodel import Session

from beton.database import open_database
from beton.export import read_tables
from beton.preferences import data_dir, load_preferences, settings_file

ROWS = [("2026-01-01", 4, None, 7.5), ("2026-01-02", None, 2, None), ("2026-01-03", 5, 1, 0)]
COLUMNS = ("day", "mood", "energy", "sleep")
FIRST, SECOND, THIRD = (date(2026, 1, number) for number in (1, 2, 3))


def upgraded():
    with Session(open_database(data_dir())) as database:
        tables = read_tables(database)
    scores = {(row["day"], row["rating"]): row["score"] for row in tables["score"]}
    assert scores == {
        (FIRST, "Mood"): 4,
        (SECOND, "Energy"): 2,
        (THIRD, "Mood"): 5,
        (THIRD, "Energy"): 1,
    }
    return {row["day"]: row["hours"] for row in tables["sleep"]} == {FIRST: 7.5, THIRD: 0}


def test_an_older_journal_keeps_its_ratings(client):
    with closing(sqlite3.connect(data_dir() / "beton.db")) as old:
        old.execute("CREATE TABLE dayrating (day DATE PRIMARY KEY, mood INT, energy INT, sleep)")
        old.executemany("INSERT INTO dayrating VALUES (?, ?, ?, ?)", ROWS)
        old.commit()
    assert "checked" in client.get("/day/2026-01-01").text
    assert upgraded()
    open_database.cache_clear()
    assert upgraded()


def test_an_older_export_keeps_its_ratings(client):
    ratings = [dict(zip(COLUMNS, row, strict=True)) for row in ROWS]
    content = BytesIO()
    with ZipFile(content, "w") as archive:
        archive.writestr("journal.json", json.dumps({"journalpage": [], "dayrating": ratings}))
        archive.writestr("settings.json", '{"mood": false}')
    client.post("/import", files={"export": ("beton.zip", content.getvalue())})
    assert upgraded()
    assert load_preferences().ratings == ["Energy"]


def test_older_settings_keep_the_ratings_you_use(client):
    for old, ratings in [("{}", ["Mood", "Energy"]), ('{"energy": false}', ["Mood"]), ("[]", None)]:
        settings_file().write_text(old)
        assert load_preferences().ratings == (ratings or ["Mood", "Energy"])


def test_a_review_without_steps_stays_away(client):
    for old, review in [
        ("{}", True),
        ('{"review_questions": false}', True),
        ('{"review_questions": false, "review_tomorrow": false}', False),
    ]:
        settings_file().write_text(old)
        assert load_preferences().review == review


def test_older_goals_keep_the_day_you_ticked_them(client):
    with closing(sqlite3.connect(data_dir() / "beton.db")) as old:
        old.execute(
            "CREATE TABLE goal (id INTEGER PRIMARY KEY, title VARCHAR NOT NULL, measure VARCHAR "
            "NOT NULL, period VARCHAR NOT NULL, target INTEGER NOT NULL, done_on DATE)"
        )
        old.execute("INSERT INTO goal VALUES (1, 'Swim', 'own', 'once', 1, '2026-01-01')")
        old.execute("INSERT INTO goal VALUES (2, '', 'plan', 'week', 5, NULL)")
        old.commit()
    for _again in range(2):
        assert "1</b> of 2 goals reached" in client.get("/goals").text
        open_database.cache_clear()
    client.post("/goals", data={"measure": "plan", "period": "month", "target": 5})
    assert "of 3 goals reached" in client.get("/goals").text


def test_an_older_export_keeps_its_goals(client):
    goal = {"id": 1, "title": "Swim", "measure": "own", "period": "once", "target": 1}
    goals = [goal | {"done_on": "2026-01-01"}, goal | {"id": 2, "done_on": None}]
    content = BytesIO()
    with ZipFile(content, "w") as archive:
        archive.writestr("journal.json", json.dumps({"journalpage": [], "goal": goals}))
    client.post("/import", files={"export": ("beton.zip", content.getvalue())})
    assert "<b>1</b> of 2 goals reached" in client.get("/goals").text


def test_an_older_journal_learns_not_to_use_numbers_again(client):
    client.post("/tasks", data={"title": "Pay the rent", "due": "2030-01-01"})
    client.post("/tasks", data={"title": "Call mum"})
    with closing(sqlite3.connect(data_dir() / "beton.db")) as old:
        [written] = old.execute("SELECT sql FROM sqlite_master WHERE name = 'task'").fetchone()
        old.execute("ALTER TABLE task RENAME TO new")
        old.execute(written.replace(" AUTOINCREMENT", ""))
        old.execute("INSERT INTO task SELECT * FROM new")
        old.execute("DROP TABLE new")
        old.commit()
    for _start in range(2):
        open_database.cache_clear()
        page = client.get("/tasks").text
        assert "Pay the rent" in page
        assert "Call mum" in page
    client.delete("/tasks/2")
    client.post("/tasks", data={"title": "Water the plants"})
    assert 'id="task-3"' in client.get("/tasks").text
