"""What each setting changes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta

import pytest

from beton.calendar import Square
from beton.preferences import Preferences, load_preferences, save_preferences
from beton.reading import read_plan, write_clock

TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)


def choose(client, **choices):
    assert client.post("/settings/choices", data=choices).status_code == 204


@pytest.mark.parametrize(
    ("moment", "text"), [(time(18), "6pm"), (time(0, 5), "12:05am"), (time(12, 30), "12:30pm")]
)
def test_a_12_hour_clock_can_be_read_again(client, moment, text):
    assert write_clock(moment) == f"{moment:%H:%M}"
    choose(client, clock="12")
    assert write_clock(moment) == text
    assert read_plan(f"{text} Gym", TODAY).start == moment


def test_the_menu_follows_your_order(client):
    order = ["notes", "tasks", "gone"]
    menu = client.post("/settings/modules", data={"order": order, "enabled": order}).text
    places = [menu.index(f'href="/{name}"') for name in ("notes", "tasks", "jobs", "insights")]
    assert places == sorted(places)


@pytest.mark.parametrize(
    ("planned", "done", "habits", "shade"),
    [(4, 2, 0, 50), (3, 2, 5, 66), (2, 2, 0, 100), (9, 1, 0, 15), (3, 0, 2, 15), (3, 0, 0, 0)],
)
def test_a_day_is_as_blue_as_much_of_the_plan_is_done(planned, done, habits, shade):
    assert Square(YESTERDAY, planned, done, habits).shade == shade


def test_your_own_colour(client):
    choose(client, colour="own", own_colour="#ff2d95")
    page = client.get("/").text
    assert 'data-colour="own"' in page
    assert "--own: #ff2d95" in page
    assert "#ff2d95" in client.get("/settings/arrow/ff2d95.svg").text
    for wrong in ("red", "#ff2d95; x: url(//evil.example)"):
        answer = client.post("/settings/choices", data={"own_colour": wrong})
        assert answer.status_code == 422


@pytest.mark.parametrize(
    ("address", "view"), [(f"/calendar/week/{TODAY}", "week"), ("/calendar/2026", "year")]
)
def test_the_calendar_opens_the_way_you_left_it(client, address, view):
    assert 'class="wall"' in client.get("/").text
    client.get(address)
    assert f'class="{view}"' in client.get("/").text


def test_a_phone_starts_with_the_week_and_keeps_its_own_view(client):
    phone = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) Mobile/15E148"}
    assert 'class="week"' in client.get("/", headers=phone).text
    assert 'class="wall"' in client.get("/").text
    client.get("/calendar/2026", headers=phone)
    assert 'class="year"' in client.get("/", headers=phone).text
    assert 'class="wall"' in client.get("/").text


def test_defaults_come_back_without_touching_what_you_wrote(client):
    mine = {"habits": ["Swim"], "ratings": ["Stress"], "questions": ["Why?"], "order": ["notes"]}
    save_preferences(Preferences(theme="dark", idle=0, sleep=False, review=False, **mine))
    client.post("/settings/defaults")
    assert load_preferences() == Preferences(sleep=False, review=False, **mine)


def test_changes_at_the_same_time_all_count(client):
    choices = [("theme", "dark"), ("examples", "true"), ("size", "large"), ("clock", "12")] * 4
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda pair: choose(client, **{pair[0]: pair[1]}), choices))
    chosen = {"theme": "dark", "examples": True, "size": "large", "clock": "12"}
    assert load_preferences() == Preferences(disabled_modules=set(), **chosen)
