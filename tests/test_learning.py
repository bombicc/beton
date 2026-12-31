import pytest

from beton.links import complete_link


@pytest.fixture
def topic(client):
    client.post("/learning", data={"name": "SQL"})
    client.post("/learning/1/resources", data={"title": "Joins", "link": "https://example.com"})


def test_topics_hold_resources(client, topic):
    page = client.get("/learning").text
    assert "SQL" in page
    assert '<a href="https://example.com"' in page


def test_progress_is_saved(client, topic):
    assert client.put("/learning/resources/1/progress", data={"progress": 45}).status_code == 204
    assert "<output>45%</output>" in client.get("/learning").text
    assert client.put("/learning/resources/1/progress", data={"progress": 101}).status_code == 422


def test_only_web_links_can_be_opened(client, topic):
    client.post("/learning/1/resources", data={"title": "Bad", "link": "javascript:alert(1)"})
    assert 'href="javascript:' not in client.get("/learning").text


def test_removing_a_topic_removes_its_resources(client, topic):
    assert "Joins" not in client.delete("/learning/1").text
    assert client.delete("/learning/resources/1").status_code == 404


def test_names_and_links_can_be_corrected(client, topic):
    assert "Databases" in client.put("/learning/1", data={"name": "Databases"}).text
    correction = {"title": "Join types", "link": "www.example.com/joins"}
    page = client.put("/learning/resources/1", data=correction).text
    assert '<a href="https://www.example.com/joins"' in page
    assert "Join types" in page


def test_finishing_and_reopening(client, topic):
    progress = "/learning/resources/1/progress"
    assert "Finished" in client.put(progress, data={"progress": 100}).text
    assert "Finished" not in client.put(progress, data={"progress": 95}).text


def test_the_summary_counts_finished_resources(client, topic):
    assert "Nothing finished yet</h1>" in client.get("/learning").text
    page = client.put("/learning/resources/1/progress", data={"progress": 100}).text
    assert "<b>1</b> of 1 finished</h1>" in page


@pytest.mark.parametrize(
    ("typed", "link"),
    [
        (" www.example.com ", "https://www.example.com"),
        ("example.com:8080/a?b", "https://example.com:8080/a?b"),
        ("http://example.com", "http://example.com"),
        ("https://[x", "https://[x"),
        ("", ""),
        ("localhost:3000", "https://localhost:3000"),
        ("Udemy", "Udemy"),
        ("Ask Ana.", "Ask Ana."),
    ],
)
def test_links_are_completed(typed, link):
    assert complete_link(typed) == link
