import json
from io import BytesIO
from zipfile import ZipFile

from conftest import use_modules

HTML = "<script>alert(1)</script>"


def add(client, title="Gift ideas", **details):
    return client.post("/notes", data={"title": title} | details)


def test_a_new_note_opens_and_keeps_what_you_write(client):
    assert "No notes yet</h1>" in client.get("/notes").text
    assert add(client).headers["hx-redirect"] == "/notes/1"
    text = "\nA plant\n\nțară, 日記"
    assert client.put("/notes/1", data={"title": "Gifts", "text": text}).status_code == 204
    assert ">\nGifts</textarea>" in client.get("/notes/1").text
    assert f">\n{text}</textarea>" in client.get("/notes/1").text
    assert "<b>1</b> note</h1>" in client.get("/notes").text


def test_quick_notes_are_only_saved(client):
    response = add(client, quick="true")
    assert response.status_code == 204
    assert "hx-redirect" not in response.headers
    assert "Gift ideas" in client.get("/notes").text


def test_notes_without_a_title(client):
    add(client, "  ")
    assert "No notes yet" in client.get("/notes").text
    add(client)
    client.put("/notes/1", data={"title": " ", "text": "Still here"})
    page = client.get("/notes").text
    assert "<strong>Untitled</strong>" in page
    assert "Still here" in page


def test_the_note_changed_last_comes_first(client):
    add(client, "Older")
    add(client, "Newer")
    page = client.get("/notes").text
    assert page.index("Newer") < page.index("Older")
    client.put("/notes/1", data={"title": "Older", "text": "More"})
    page = client.get("/notes").text
    assert page.index("Older") < page.index("Newer")


def test_removing_a_note(client):
    add(client)
    assert client.delete("/notes/1").headers["hx-redirect"] == "/notes"
    assert client.get("/notes/1").status_code == 404
    assert client.put("/notes/1", data={"title": "Late", "text": "Save"}).status_code == 404


def test_an_old_tab_cannot_write_over_a_new_note(client):
    add(client, "Old list")
    client.delete("/notes/1")
    add(client, "New note")
    assert client.put("/notes/1", data={"title": "Old list"}).status_code == 404
    assert "New note" in client.get("/notes/2").text


def test_notes_cannot_inject_html(client):
    add(client, HTML)
    client.put("/notes/1", data={"title": HTML, "text": f"</textarea>{HTML}"})
    pages = [client.get("/notes"), client.get("/notes/1")]
    pages.append(client.post("/search", data={"words": "alert"}))
    assert all("alert(1)" in page.text and HTML not in page.text for page in pages)


def test_search_finds_titles_and_texts_while_the_module_is_on(client):
    add(client, "Interview answers")
    client.put("/notes/1", data={"title": "Interview answers", "text": "My strengths"})
    for words in ("interview", "strengths", "strengths interview"):
        page = client.post("/search", data={"words": words}).text
        assert "<small>Note</small>" in page
        assert 'href="/notes/1#found"' in page

    use_modules(client, without="notes")
    assert client.get("/notes/1").status_code == 404
    assert "Nothing found" in client.post("/search", data={"words": "strengths"}).text


def test_notes_are_exported(client):
    add(client)
    archive = ZipFile(BytesIO(client.get("/export").content))
    assert json.loads(archive.read("journal.json"))["note"][0]["title"] == "Gift ideas"
