"""On the very first day, the next place to use says so itself."""

from datetime import date, timedelta

import pytest

TODAY = date.today()
YESTERDAY, TOMORROW = TODAY - timedelta(days=1), TODAY + timedelta(days=1)


def next_step(client, day=TODAY):
    return client.get(f"/day/{day}").text.split('data-next="')[1].split('"')[0]


def test_each_step_leads_to_the_next(client):
    assert 'placeholder="What do you want to do today? Type it here"' in client.get("/").text
    page = client.post(f"/day/{TODAY}/plan", data={"text": "Gym"}).text
    assert page.count("Done with it? Tick it off") == 1
    assert "What do you want to do today?" not in page
    page = client.post("/plan/1/done").text
    assert "Done with it?" not in page
    assert 'data-write="See your square?' in page
    assert 'placeholder="See your square?' in client.get("/").text
    client.put(f"/day/{TODAY}/journal", data={"text": "A good day"})
    assert next_step(client) == ""
    assert 'placeholder="Write about your day"' in client.get("/").text


def test_only_the_first_thing_says_it(client):
    client.post("/tasks", data={"title": "Pay the rent", "due": TODAY})
    assert client.get("/").text.count("Done with it?") == 1
    for title in ("Gym", "Swim"):
        client.post(f"/day/{TODAY}/plan", data={"text": title})
    assert client.get("/").text.count("Done with it?") == 1


def test_other_days_say_nothing(client):
    assert next_step(client, TOMORROW) == ""
    assert next_step(client, YESTERDAY) == ""


@pytest.mark.parametrize(
    ("address", "data"),
    [("plan", {"text": "Gym"}), ("habit", {"habit": "Read"}), ("journal", {"text": "Hello"})],
)
def test_only_on_the_first_day(client, address, data):
    client.request(
        "PUT" if address == "journal" else "POST", f"/day/{YESTERDAY}/{address}", data=data
    )
    assert next_step(client) == ""
