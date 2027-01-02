import json
from datetime import date, timedelta
from io import BytesIO
from urllib.parse import quote
from zipfile import ZipFile

import pytest
from conftest import use_modules
from PIL import ExifTags, Image

from beton.preferences import data_dir

TODAY = date.today()


def upload(client, name, content=b"content"):
    return client.post(f"/day/{TODAY}/files", files={"files": (name, content)})


def test_pictures_are_shown_and_other_files_are_downloaded(client):
    assert '<img src="/files/1/preview"' in upload(client, "beach.JPG").text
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


def test_a_new_photo_is_not_mistaken_for_a_removed_one(client):
    upload(client, "beach.jpg", b"beach")
    client.delete("/files/1")
    upload(client, "river.jpg", b"river")
    assert client.get("/files/1").status_code == 404
    photo = client.get("/files/2")
    assert photo.content == b"river"
    assert photo.headers["cache-control"] == "no-cache"


def test_photos_from_every_day_come_together(client):
    assert "No photos yet" in client.get("/photos").text
    client.post("/day/2020-02-28/files", files={"files": ("older.jpg", b"content")})
    client.post("/day/2020-03-01/files", files={"files": ("newer.jpg", b"content")})
    upload(client, "letter.pdf")
    upload(client, "phone.heic")
    page = client.get("/photos").text
    assert "2 photos on 2 days" in page
    assert page.index("March 2020") < page.index("newer.jpg") < page.index("February 2020")
    assert 'href="/day/2020-02-28"' in page
    assert "letter.pdf" not in page and "phone.heic" not in page


def test_photos_skip_missing_files(client):
    upload(client, "lost.jpg")
    [stored] = (data_dir() / "files").iterdir()
    stored.unlink()
    upload(client, "beach.jpg")
    page = client.get("/photos").text
    assert "1 photo on 1 day<" in page
    assert "lost.jpg" not in page


def test_days_keep_their_photos_without_the_photos_page(client):
    use_modules(client, without="photos")
    assert client.get("/photos").status_code == 404
    assert "beach.jpg" in upload(client, "beach.jpg").text


def test_search_finds_words_everywhere(client):
    client.put(f"/day/{TODAY}/journal", data={"text": "Long walk by the river"})
    client.post("/tasks", data={"title": "Photograph the River"})
    client.post("/jobs", data={"company": "Riverbank"})
    page = client.post("/search", data={"words": "river"}).text
    assert all(f"<small>{kind}</small>" in page for kind in ("Journal", "Task", "Job"))
    assert "Nothing found" in client.post("/search", data={"words": "100%"}).text


def test_search_finds_words_in_any_order(client):
    client.put(f"/day/{TODAY}/journal", data={"text": "The joins exercise worked"})
    assert "joins exercise" in client.post("/search", data={"words": "exercise joins"}).text
    assert "Nothing found" in client.post("/search", data={"words": "joins missing"}).text


def test_search_says_when_there_is_more(client):
    for number in range(50):
        client.post(f"/day/{TODAY}/plan", data={"text": f"Gym {number}"})
    assert "first 50" not in client.post("/search", data={"words": "gym"}).text
    client.post(f"/day/{TODAY}/plan", data={"text": "Gym again"})
    page = client.post("/search", data={"words": "gym"}).text
    assert "first 50" in page
    assert page.count("<a ") == 50


def test_search_knows_the_names_of_files_habits_and_goals(client):
    upload(client, "Swimming course.pdf")
    client.post("/lists/habits", data={"entry": "Swim far"})
    client.post("/goals", data={"measure": "own", "period": "year", "title": "Swim a kilometre"})
    client.post("/goals", data={"measure": "journal", "period": "week", "target": 2})
    assert "/goals#row-2" in client.post("/search", data={"words": "days written"}).text
    page = client.post("/search", data={"words": "swim"}).text
    for link in (f"/day/{TODAY}#file-1", "/habits#strip-Swim%20far", "/goals#row-1"):
        assert f'href="{link}"' in page
    use_modules(client, without="habits")
    page = client.post("/search", data={"words": "swim"}).text
    assert "/goals#" in page
    assert "/habits#" not in page


def test_search_shows_where_the_words_are_together(client):
    text = "Ana called. " + "Nothing else happened. " * 20 + "Lunch with Ana at the lake."
    client.put(f"/day/{TODAY}/journal", data={"text": text})
    page = client.post("/search", data={"words": "ana lunch"}).text
    assert "Lunch with Ana at the lake" in page
    assert "Ana called" not in page


def test_a_job_says_where_the_words_are(client):
    client.post("/jobs", data={"company": "Contoso", "role": "Analyst"})
    client.put("/jobs/1", data={"role": "Analyst", "cv": "Short version"})
    assert "Contoso Analyst · Short version" in client.post("/search", data={"words": "short"}).text
    assert "Contoso Analyst</span>" in client.post("/search", data={"words": "contoso"}).text


def test_curly_quotes_are_the_same_as_straight_ones(client):
    client.put(f"/day/{TODAY}/journal", data={"text": "Radu’s birthday"})  # noqa: RUF001
    assert "birthday" in client.post("/search", data={"words": "radu's"}).text


def test_what_you_do_every_day_does_not_bury_the_rest(client):
    for ago in range(60):
        client.post(f"/day/{TODAY - timedelta(days=ago)}/plan", data={"text": "Study SQL"})
    client.post("/tasks", data={"title": "Finish the SQL book"})
    page = client.post("/search", data={"words": "sql"}).text
    assert page.count("Study SQL") == 1
    assert f"/day/{TODAY}#" in page
    assert page.index("Finish the SQL book") < page.index("Study SQL")


def test_search_skips_hidden_modules(client):
    client.post("/tasks", data={"title": "River"})
    use_modules(client, without="tasks")
    assert "Nothing found" in client.post("/search", data={"words": "river"}).text


def test_export_contains_text_and_files(client):
    client.put(f"/day/{TODAY}/journal", data={"text": "Zi bună"})
    upload(client, "beach.jpg")
    archive = ZipFile(BytesIO(client.get("/export").content))
    assert json.loads(archive.read("journal.json"))["journalpage"][0]["text"] == "Zi bună"
    assert "Read" in json.loads(archive.read("settings.json"))["habits"]
    assert archive.read(f"files/{TODAY}/1-beach.jpg") == b"content"


def test_search_ignores_accents_and_capitals(client):
    client.post("/tasks", data={"title": "Întâlnire cu Ștefan"})
    for words in ("ștefan", "STEFAN", "intalnire"):
        assert "Întâlnire cu Ștefan" in client.post("/search", data={"words": words}).text


def test_search_knows_letters_that_are_hard_to_type(client):
    client.post("/tasks", data={"title": "Flight to Łódź, then Tromsø"})
    for words in ("lodz", "tromso", "Łódź"):
        assert "Flight to Łódź" in client.post("/search", data={"words": words}).text


def test_iphone_photos_become_pictures(client):
    photo = BytesIO()
    Image.effect_noise((1200, 900), 50).convert("RGB").save(photo, "HEIF")
    assert 'alt="beach.jpg"' in upload(client, "beach.HEIC", photo.getvalue()).text
    assert client.get("/files/1").headers["content-type"] == "image/jpeg"

    small, large = client.get("/files/1/preview").content, client.get("/files/1").content
    assert len(small) < len(large)
    client.delete("/files/1")
    assert client.get("/files/1/preview").status_code == 404
    assert not any((data_dir() / "previews").iterdir())


def test_previews_fall_back_to_the_photo(client):
    upload(client, "broken.jpg", b"not a picture")
    assert client.get("/files/1/preview").content == b"not a picture"
    upload(client, "letter.pdf")
    assert client.get("/files/2/preview").status_code == 404


def test_results_lead_to_the_exact_place(client):
    client.post(f"/day/{TODAY}/plan", data={"text": "River walk"})
    client.post("/tasks", data={"title": "River map"})
    client.post("/learning", data={"name": "Rivers"})
    client.post("/learning/1/resources", data={"title": "River atlas"})
    client.put(f"/review/{TODAY}/answers", data={"question": "What went well?", "text": "River"})
    results = client.post("/search", data={"words": "river"}).text
    for page, place in [
        (f"/day/{TODAY}", "item-1"),
        (f"/day/{TODAY}", "answer-What went well?"),
        ("/tasks", "task-1"),
        ("/learning", "topic-1"),
        ("/learning", "resource-1"),
    ]:
        assert f'href="{page}#{quote(place)}"' in results
        assert f'id="{place}"' in client.get(page).text


def test_every_finished_task_can_be_found(client):
    for number in range(1, 41):
        client.post("/tasks", data={"title": "Water the plants"})
        client.post(f"/tasks/{number}/done")
    page = client.get("/tasks").text
    assert all(f'id="task-{number}"' in page for number in range(1, 41))


def test_previews_stand_upright(client):
    photo, sideways = BytesIO(), Image.Exif()
    sideways[ExifTags.Base.Orientation] = 6  # how a phone marks a photo taken upright
    Image.new("RGB", (1200, 900)).save(photo, "JPEG", exif=sideways)
    upload(client, "tower.jpg", photo.getvalue())
    with Image.open(BytesIO(client.get("/files/1/preview").content)) as preview:
        assert preview.size == (800, 1066)
        assert ExifTags.Base.Orientation not in preview.getexif()


@pytest.mark.parametrize(
    ("size", "turned", "shape"),
    [((1200, 900), 1, 1.333), ((1200, 900), 6, 0.75), ((900, 90), 1, 10)],
)
def test_photos_keep_their_shape(client, size, turned, shape):
    photo, exif = BytesIO(), Image.Exif()
    exif[ExifTags.Base.Orientation] = turned
    Image.new("RGB", size).save(photo, "JPEG", exif=exif)
    upload(client, "tower.jpg", photo.getvalue())
    for page in ("/", "/photos"):
        assert f"--shape: {shape}" in client.get(page).text


def test_whole_words_come_first(client):
    client.post("/jobs", data={"company": "Contoso", "role": "Data Analyst"})
    client.post("/jobs", data={"company": "Fabrikam", "role": "Data Analyst"})
    client.put("/jobs/2", data={"notes": "More analysis. Ana knows the team."})
    client.put(f"/day/{TODAY}/journal", data={"text": "Lunch with Ana, the analyst"})
    page = client.post("/search", data={"words": "ana"}).text
    assert page.index("Ana knows") < page.index("Lunch with") < page.index("Contoso")
    page = client.post("/search", data={"words": "anal"}).text  # not a whole word yet
    assert page.index("Contoso") < page.index("Lunch with")
