import json
from datetime import date, datetime, time
from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi import UploadFile
from sqlmodel import Session, SQLModel

from beton.database import open_database
from beton.export import read_tables
from beton.files import files_dir, keep_file
from beton.preferences import Preferences, data_dir, load_preferences, save_preferences

DAY = date(2024, 2, 29)
NAMES = ['Ana\'s "plan" 🌊.jpg', "ziua bună/a\\b.pdf", "ziua bună/a\\b.pdf"]
VALUES = {
    bool: [True, False],
    int: [7, 8],
    float: [7.5, 0.0],
    str: ['Zi bună, "Ana" 🌊\nit\'s 50% / <b>', ""],
    date: [DAY, date(1999, 12, 31)],
    time: [time(9, 5), time(0, 0)],
    datetime: [datetime(2026, 1, 2, 14, 30), datetime(2026, 1, 2, 0, 0, 0, 5)],
}


def make_row(columns, number):
    # The text columns of SQLModel don't name their type.
    return {c.name: VALUES.get(c.type.python_type, VALUES[str])[number] for c in columns}


@pytest.fixture
def full(client):
    """A journal with rows in every table, also in those that are added later."""
    with Session(open_database(data_dir())) as database:
        for table in SQLModel.metadata.tables.values():
            columns = table.columns
            rows = [make_row(columns, 0), make_row(columns, 1)]
            if "id" in columns:
                empty = {c.name: None for c in columns if c.nullable}
                rows.append(rows[0] | empty | {"id": 900})
            if table.name != "attachment":
                database.connection().execute(table.insert(), rows)
        for number, name in enumerate(NAMES):
            content = BytesIO(b"%d" % number * 100_000)
            keep_file(database, DAY, UploadFile(content, filename=name))
    save_preferences(Preferences(theme="dark", habits=["Înot 🏊"], disabled_modules={"jobs"}))
    return client


def export(client):
    return client.get("/export").content


def bring_back(client, content, **data):
    return client.post("/import", files={"export": ("beton.zip", content)}, data=data)


def everything():
    """All rows, files and settings. How files are called on disk doesn't matter."""
    with Session(open_database(data_dir())) as database:
        tables = read_tables(database)
    stored = [row.pop("stored_as") for row in tables["attachment"]]
    files = [(files_dir() / name).read_bytes() for name in stored]
    on_disk = {path.name for path in files_dir().iterdir()} if files_dir().exists() else set()
    assert on_disk == set(stored)
    return tables, files, load_preferences()


def change(content, edit=None, leave_out=(), folder=""):
    """The same export, with other rows or without some files."""
    old, new = ZipFile(BytesIO(content)), BytesIO()
    with ZipFile(new, "w") as archive:
        for name in old.namelist():
            data = old.read(name)
            if edit and name == "journal.json":
                data = json.dumps(edit(json.loads(data)) or {})
            if not name.startswith(tuple(leave_out)):
                archive.writestr(folder + name, data)
    return new.getvalue()


def test_everything_survives_in_an_empty_journal(full, tmp_path, monkeypatch):
    before, content = everything(), export(full)
    assert all(before[0].values())
    monkeypatch.setenv("BETON_DATA_DIR", str(tmp_path / "new mac"))
    assert bring_back(full, content).headers["hx-redirect"] == "/"
    assert everything() == before
    assert full.get(f"/day/{DAY}").status_code == 200


def test_import_replaces_what_is_there_and_keeps_a_copy(full):
    before, content = everything(), export(full)
    full.put(f"/day/{DAY}/journal", data={"text": "Changed"})
    full.delete("/files/1")
    full.post(f"/day/{DAY}/files", files={"files": ("new.txt", b"new")})
    save_preferences(Preferences())
    changed = everything()
    bring_back(full, content)
    assert everything() == before
    [copy] = (data_dir() / "backups").glob("*.zip")
    assert copy.name in full.get("/settings").text
    bring_back(full, copy.read_bytes())
    assert everything() == changed


def test_only_the_newest_safety_copies_stay(client):
    for _ in range(7):
        bring_back(client, export(client))
    assert len(list((data_dir() / "backups").glob("*.zip"))) == 5


def drop_table(tables):
    return {"task": tables["task"]}


def add_table(tables):
    return tables | {"dream": []}


def add_column(tables):
    tables["task"][0]["colour"] = "red"
    return tables


def break_value(tables):
    tables["task"][-1]["due"] = "soon"
    return tables


def repeat_id(tables):
    tables["goal"] += tables["goal"]
    return tables


@pytest.mark.parametrize(
    "damage",
    [
        lambda _: b"\xff\xd8 a photo",
        lambda content: content[: len(content) // 2],
        lambda content: content.replace(b"0" * 50, b"9" * 50, 1),  # inside a file
        lambda content: change(content, leave_out=["journal.json"]),
        lambda content: change(content, leave_out=["files/"]),
        *(
            lambda content, edit=edit: change(content, edit)
            for edit in (drop_table, add_table, add_column, break_value, repeat_id)
        ),
    ],
)
def test_a_bad_zip_changes_nothing(full, damage):
    content = damage(export(full))
    before = everything()
    answer = bring_back(full, content)
    assert "hx-redirect" not in answer.headers
    assert "othing was changed" in answer.text
    assert everything() == before
    assert not list((data_dir() / "backups").glob("*.zip"))


def test_a_failure_halfway_changes_nothing(full, monkeypatch):
    content, before = export(full), everything()

    def fail(_):
        raise OSError("No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail)
        assert "nothing was changed" in bring_back(full, content).text
    assert everything() == before


def test_exports_from_an_older_beton_work(full):
    def make_older(tables):
        del tables["goal"]
        for row in tables["application"]:
            del row["salary"]
        return tables

    before = everything()
    content = change(export(full), make_older, leave_out=["settings.json"])
    bring_back(full, content)
    tables, files, preferences = everything()
    assert tables["goal"] == []
    assert tables["application"][0]["salary"] == ""
    assert (tables["task"], files, preferences) == (before[0]["task"], *before[1:])


def test_an_export_that_a_mac_unpacked_and_packed_again_works(full):
    before = everything()
    bring_back(full, change(export(full), folder="beton-2026-12-28/"))
    assert everything() == before


def test_missing_files_can_be_left_out(full):
    content = change(export(full), leave_out=["files/2024-02-29/2-"])
    assert "Import without them" in bring_back(full, content).text
    bring_back(full, content, skip_missing="true")
    assert [row["id"] for row in everything()[0]["attachment"]] == [1, 3]


def test_damaged_files_can_be_left_out(full):
    content = bytearray(export(full))
    with ZipFile(BytesIO(content)) as archive:
        [photo] = [
            each for each in archive.infolist() if each.filename.startswith("files/2024-02-29/2-")
        ]
    content[photo.header_offset + 30 + len(photo.filename.encode())] ^= 255
    before = everything()
    page = bring_back(full, bytes(content)).text
    assert "Some files in this zip are damaged" in page
    assert "Import without them" in page
    assert everything() == before
    bring_back(full, bytes(content), skip_missing="true")
    assert [row["id"] for row in everything()[0]["attachment"]] == [1, 3]
    assert len(list(files_dir().iterdir())) == 2


def test_a_zip_cannot_write_outside_the_folder(full, tmp_path):
    def rename(tables):
        tables["attachment"][0] |= {"name": "../../x.html", "stored_as": "../../x.html"}
        return tables

    bring_back(full, change(export(full), rename))
    [row, *_] = everything()[0]["attachment"]
    assert row["name"] == "x.html"
    assert not list(tmp_path.parent.glob("x.html"))


def test_invalid_settings_get_their_default(client):
    settings = {"theme": "plum", "habits": ["Swim"], "idle": -1, "new": True}
    content = BytesIO()
    with ZipFile(content, "w") as archive:
        archive.writestr("journal.json", '{"journalpage": []}')
        archive.writestr("settings.json", json.dumps(settings))
    bring_back(client, content.getvalue())
    assert load_preferences() == Preferences(habits=["Swim"])
    assert client.get("/").status_code == 200


def test_other_websites_cannot_import(client):
    files = {"export": ("beton.zip", b"")}
    answer = client.post("/import", files=files, headers={"origin": "https://example.com"})
    assert answer.status_code == 403
