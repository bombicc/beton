"""What each setting changes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta

import pytest

from beton.calendar import Square, read_plan, write_clock
from beton.preferences import Preferences, load_preferences, save_preferences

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


def test_sleep_that_is_switched_off_keeps_its_hours(client):
    client.put(f"/day/{TODAY}/sleep", data={"hours": 8})
    choose(client, sleep="false")
    assert 'name="hours"' not in client.get("/").text
    choose(client, sleep="true")
    assert 'name="hours" min="0" max="24" step="any" value="8"' in client.get("/").text


def test_review_steps_can_be_switched_off(client):
    choose(client, review_plan="false", review_habits="false")
    assert f"/review/{TODAY}/questions" in client.get("/").text
    page = client.get(f"/review/{TODAY}/plan")
    assert page.url.path == f"/review/{TODAY}/questions"
    assert "step 1 of 2" in page.text
    choose(client, review_questions="false", review_tomorrow="false")
    assert "/review/" not in client.get("/").text
    assert client.get(f"/review/{TODAY}/plan").url.path == f"/day/{TODAY}"


@pytest.mark.parametrize(("done", "full", "level"), [(1, 3, 2), (3, 3, 5), (4, 8, 3), (0, 8, 0)])
def test_what_counts_as_a_full_day(done, full, level):
    assert Square(YESTERDAY, planned=9, done=done, full_day=full).style == f"level-{level}"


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


def test_defaults_come_back_without_touching_what_you_wrote(client):
    mine = {"habits": ["Swim"], "ratings": ["Stress"], "questions": ["Why?"], "order": ["notes"]}
    save_preferences(Preferences(theme="dark", idle=0, sleep=False, **mine))
    client.post("/settings/defaults")
    assert load_preferences() == Preferences(**mine)


def test_changes_at_the_same_time_all_count(client):
    choices = [("theme", "dark"), ("sleep", "false"), ("size", "large"), ("clock", "12")] * 4
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda pair: choose(client, **{pair[0]: pair[1]}), choices))
    assert load_preferences() == Preferences(theme="dark", sleep=False, size="large", clock="12")
