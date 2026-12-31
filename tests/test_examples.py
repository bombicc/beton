from datetime import date, timedelta

import pytest

TODAY = date.today()
PAGES = ["/", "/tasks", "/jobs", "/learning", "/habits", "/notes", "/goals", "/insights"]


@pytest.fixture
def curious_client(client):
    """Someone who switched the examples on."""
    client.post("/settings/choices", data={"examples": "true"})
    return client


@pytest.mark.parametrize("page", PAGES)
def test_examples_only_show_when_asked_for(client, page):
    assert "example" not in client.get(page).text
    client.post("/settings/choices", data={"examples": "true"})
    assert "example" in client.get(page).text


def test_examples_make_place_for_the_real_thing(curious_client):
    client = curious_client
    assert "example" not in client.post(f"/day/{TODAY}/plan", data={"text": "Swim"}).text
    assert "example" not in client.post("/tasks", data={"title": "Swim"}).text
    assert "example" not in client.post("/jobs", data={"company": "Contoso"}).text
    assert "example" not in client.post("/learning", data={"name": "SQL"}).text
    client.post("/notes", data={"title": "Gift ideas"})
    assert "example" not in client.get("/notes").text


def test_a_used_plan_never_shows_examples_again(curious_client):
    tomorrow = TODAY + timedelta(days=1)
    assert "example" in curious_client.get(f"/day/{tomorrow}").text
    curious_client.post(f"/day/{TODAY}/plan", data={"text": "Swim"})
    assert "example" not in curious_client.get(f"/day/{tomorrow}").text


def test_past_days_have_no_example_plan(curious_client):
    assert "example" not in curious_client.get(f"/day/{TODAY - timedelta(days=1)}").text
