from datetime import date, timedelta

import pytest

TODAY = date.today()
PAGES = ["/", "/tasks", "/jobs", "/learning", "/habits", "/notes", "/goals", "/insights"]
OFFER = "Show an example"


@pytest.mark.parametrize("page", PAGES)
def test_a_page_you_have_not_used_offers_one_example(client, page):
    text = client.get(page).text
    assert text.count(OFFER) == 1
    assert 'example" open' not in text


def test_examples_make_place_for_the_real_thing(client):
    assert OFFER not in client.post(f"/day/{TODAY}/plan", data={"text": "Swim"}).text
    assert OFFER not in client.post("/tasks", data={"title": "Swim"}).text
    assert "example" not in client.post("/jobs", data={"company": "Contoso"}).text
    assert OFFER not in client.get("/jobs").text
    assert OFFER not in client.post("/learning", data={"name": "SQL"}).text
    client.post("/notes", data={"title": "Gift ideas"})
    assert OFFER not in client.get("/notes").text


def test_a_used_plan_never_shows_examples_again(client):
    tomorrow = TODAY + timedelta(days=1)
    assert OFFER in client.get(f"/day/{tomorrow}").text
    client.post(f"/day/{TODAY}/plan", data={"text": "Swim"})
    assert OFFER not in client.get(f"/day/{tomorrow}").text


def test_past_days_have_no_example_plan(client):
    assert OFFER not in client.get(f"/day/{TODAY - timedelta(days=1)}").text
