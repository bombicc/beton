import json
from datetime import date
from io import BytesIO
from zipfile import ZipFile

from beton.preferences import data_dir

TODAY = date.today()


def upload(client, name, content=b"content"):
    return client.post(f"/day/{TODAY}/files", files={"files": (name, content)})


def test_pictures_are_shown_and_other_files_are_downloaded(client):
    assert '<img src="/files/1"' in upload(client, "beach.JPG").text
    upload(client, "page.html", b"<script>alert(1)</script>")
    assert client.get("/files/1").headers["content-disposition"].startswith("inline")
    assert client.get("/files/2").headers["content-disposition"].startswith("attachment")


def test_file_names_cannot_leave_the_folder(client):
    upload(client, "../../outside.txt")
    [stored] = (data_dir() / "files").iterdir()
    assert stored.read_bytes() == b"content"


def test_removing_a_file_deletes_it(client):
    upload(client, "beach.jpg")
    assert "beach.jpg" not in client.delete("/files/1").text
    assert list((data_dir() / "files").iterdir()) == []


def test_search_finds_words_everywhere(client):
    client.put(f"/day/{TODAY}/journal", data={"text": "Long walk by the river"})
    client.post("/tasks", data={"title": "Photograph the River"})
    client.post("/jobs", data={"company": "Riverbank"})
    page = client.post("/search", data={"words": "river"}).text
    assert all(f"<small>{kind}</small>" in page for kind in ("Journal", "Task", "Job"))
    assert "Nothing found" in client.post("/search", data={"words": "100%"}).text


def test_search_skips_hidden_modules(client):
    client.post("/tasks", data={"title": "River"})
    client.post("/settings/modules/tasks", data={})
    assert "Nothing found" in client.post("/search", data={"words": "river"}).text


def test_export_contains_text_and_files(client):
    client.put(f"/day/{TODAY}/journal", data={"text": "Zi bună"})
    upload(client, "beach.jpg")
    archive = ZipFile(BytesIO(client.get("/export").content))
    assert json.loads(archive.read("journal.json"))["journalpage"][0]["text"] == "Zi bună"
    assert archive.read(f"files/{TODAY}/1-beach.jpg") == b"content"
