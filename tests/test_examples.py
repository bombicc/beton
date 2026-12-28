from datetime import date, timedelta

import pytest

TODAY = date.today()
PAGES = ["/", "/tasks", "/jobs", "/learning", "/habits", "/insights"]


@pytest.mark.parametrize("page", PAGES)
def test_examples_can_be_switched_off(client, page):
    assert "example" in client.get(page).text
    client.post("/settings/appearance", data={"examples": "false"})
    assert "example" not in client.get(page).text


def test_examples_make_place_for_the_real_thing(client):
    assert "example" not in client.post(f"/day/{TODAY}/plan", data={"text": "Swim"}).text
    assert "example" not in client.post("/tasks", data={"title": "Swim"}).text
    assert "example" not in client.post("/jobs", data={"company": "Contoso"}).text
    assert "example" not in client.post("/learning", data={"name": "SQL"}).text


def test_past_days_have_no_example_plan(client):
    assert "example" not in client.get(f"/day/{TODAY - timedelta(days=1)}").text
