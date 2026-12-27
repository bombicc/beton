import pytest


@pytest.fixture
def topic(client):
    client.post("/learning", data={"name": "SQL"})
    client.post("/learning/1/resources", data={"title": "Joins", "link": "https://example.com"})


def test_topics_hold_resources(client, topic):
    page = client.get("/learning").text
    assert "SQL" in page
    assert '<a href="https://example.com"' in page


def test_progress_is_saved(client, topic):
    assert client.put("/learning/resources/1", data={"progress": 45}).status_code == 204
    assert "<output>45%</output>" in client.get("/learning").text
    assert client.put("/learning/resources/1", data={"progress": 101}).status_code == 422


def test_only_web_links_can_be_opened(client, topic):
    client.post("/learning/1/resources", data={"title": "Bad", "link": "javascript:alert(1)"})
    assert "javascript:" not in client.get("/learning").text


def test_removing_a_topic_removes_its_resources(client, topic):
    assert "Joins" not in client.delete("/learning/1").text
    assert client.delete("/learning/resources/1").status_code == 404
