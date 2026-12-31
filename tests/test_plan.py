from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta

import pytest
from sqlmodel import Session

from beton.calendar import read_plan
from beton.database import open_database
from beton.preferences import data_dir
from beton.routes.today import get_unfinished

TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)


@pytest.mark.parametrize(
    ("text", "start", "end", "title"),
    [
        ("9am Gym", time(9), None, "Gym"),
        ("12:30 pm, Lunch", time(12, 30), None, "Lunch"),
        ("12am Sleep", time(0), None, "Sleep"),
        ("10:00 to 11:00 Study", time(10), time(11), "Study"),
        ("9am-5pm Work", time(9), time(17), "Work"),
        ("2-3 applications", None, None, "2-3 applications"),
        ("6:30-7pm Gym", time(18, 30), time(19), "Gym"),
        ("at 6–7pm Gym", time(18), time(19), "Gym"),  # noqa: RUF001
        ("11:30-1pm Lunch", time(11, 30), time(13), "Lunch"),
        ("Gym at 7pm", time(19), None, "Gym"),
        ("Gym 18:00-19:30", time(18), time(19, 30), "Gym"),
        ("9:00 Book the 18:00", time(9), None, "Book the 18:00"),
        ("Pay 12.50 at the bank", None, None, "Pay 12.50 at the bank"),
        ("6-7pm Yoga", time(18), time(19), "Yoga"),
        ("11-1pm Lunch", None, None, "11-1pm Lunch"),
        ("at 6pm Drinks", time(18), None, "Drinks"),
        ("at home", None, None, "at home"),
        ("9 to do", None, None, "9 to do"),
    ],
)
def test_reading_times(text, start, end, title):
    item = read_plan(text, TODAY)
    assert (item.start, item.end, item.title) == (start, end, title)


def test_correcting_a_plan_item(client):
    client.post(f"/day/{TODAY}/plan", data={"text": "18:00 Gim"})
    page = client.put("/plan/1", data={"text": "19:00 Gym"}).text
    assert "<time>19:00</time>" in page
    assert 'value="19:00 Gym"' in page


def test_what_you_add_to_a_past_day_is_done(client):
    assert ">1 of 1 done</span>" in client.post(f"/day/{YESTERDAY}/plan", data={"text": "Gym"}).text


def test_unfinished_items_can_be_planned_again(client):
    client.post(f"/day/{YESTERDAY}/plan", data={"text": "9:00 Gym"})
    client.post("/plan/1/done")
    assert "1 unfinished yesterday" in client.get("/").text
    page = client.post(f"/day/{TODAY}/plan/again/1").text
    assert "<time>09:00</time>" in page
    assert "unfinished yesterday" not in page
    assert ">0 of 1 done</span>" in client.get(f"/day/{YESTERDAY}").text


def test_unfinished_items_wait_while_you_are_away(client):
    friday, monday = date(2026, 12, 18), date(2026, 12, 21)
    plans = [("Old", friday - timedelta(days=1)), ("Gym", friday), ("Read", friday)]
    for number, (title, day) in enumerate(plans, start=1):
        client.post(f"/day/{day}/plan", data={"text": title})
        client.post(f"/plan/{number}/done")  # what you add to a past day is done already
    with Session(open_database(data_dir())) as database:
        assert [item.title for item in get_unfinished(database, monday)] == ["Gym", "Read"]
        assert get_unfinished(database, friday + timedelta(days=9)) == []


def test_the_review_offers_what_is_unfinished_today(client):
    client.post(f"/day/{TODAY}/plan", data={"text": "Gym"})
    assert "1 unfinished today" in client.get(f"/review/{TODAY}").text


def test_saves_that_overlap_do_not_fail(client):
    with ThreadPoolExecutor() as pool:
        saves = pool.map(
            lambda hours: client.put(f"/day/{TODAY}/sleep", data={"hours": hours}), [6, 7, 8, 9] * 5
        )
    assert {save.status_code for save in saves} == {204}


def test_the_browser_never_shows_an_old_copy(client):
    assert client.get("/").headers["cache-control"] == "no-store"
    assert client.get("/static/app.js").headers["cache-control"] == "no-cache"
