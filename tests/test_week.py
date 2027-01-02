from datetime import date, timedelta

import pytest
from conftest import use_modules

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
LATER = TODAY + timedelta(days=9)


@pytest.mark.parametrize(
    ("day", "title"),
    [
        ("1999-12-15", "13 to 19 December 1999"),
        ("1999-12-01", "29 Nov to 5 Dec 1999"),
        ("2000-01-01", "27 Dec 1999 to 2 Jan 2000"),
    ],
)
def test_the_title_says_which_week(client, day, title):
    assert f"<span>{title}</span>" in client.get(f"/calendar/week/{day}").text


@pytest.mark.parametrize(
    ("day", "month"), [("1999-12-01", "December"), ("2000-01-01", "December"), (TODAY, None)]
)
def test_on_a_phone_a_week_says_its_month(client, day, month):
    month = month or f"{TODAY:%B}"  # also when most of this week is in another month
    assert f'<span class="month">{month}</span>' in client.get(f"/calendar/week/{day}").text


def test_a_week_shows_its_seven_days_and_their_plans(client):
    client.post("/day/2030-06-09/plan", data={"text": "18:00 Gym"})
    client.post("/day/2030-06-10/plan", data={"text": "Too late"})
    page = client.get("/calendar/week/2030-06-05").text
    assert page.count('class="square') == 7
    assert "<time>18:00</time> <span>Gym</span>" in page
    assert "Too late" not in page
    assert 'hx-get="/calendar/week/2030-05-27"' in page
    assert 'hx-get="/calendar/week/2030-06-10"' in page


def test_a_week_belongs_to_the_month_with_most_of_it(client):
    assert 'hx-get="/calendar/2030/5"' in client.get("/calendar/week/2030-06-01").text
    assert 'hx-get="/calendar/2031/1"' in client.get("/calendar/week/2030-12-31").text


def test_moving_keeps_everything_but_the_day(client):
    client.post("/tasks", data={"title": "18:00-19:00 Gym"})
    client.post(f"/day/{TODAY}/plan/task/1")
    client.post("/plan/1/done")

    page = client.post("/plan/1/move", data={"day": str(TOMORROW), "open": str(TODAY)}).text
    assert 'id="item-1"' not in page
    for day in (TODAY, TOMORROW):  # the calendar is told about both days
        assert f'id="square-{day}"' in page
        assert f'id="items-{day}"' in page

    moved = client.get(f"/day/{TOMORROW}").text
    assert '<li id="item-1" class="editable done">' in moved
    assert 'value="18:00–19:00 Gym"' in moved  # noqa: RUF001
    assert "Finished" in client.get("/tasks").text
    client.post("/plan/1/done")
    assert "Finished" not in client.get("/tasks").text


def test_a_third_day_stays_open_while_moving(client):
    client.post(f"/day/{TODAY}/plan", data={"text": "Stays"})
    client.post(f"/day/{TOMORROW}/plan", data={"text": "Moves"})
    page = client.post("/plan/2/move", data={"day": str(LATER), "open": str(TODAY)}).text
    assert 'id="item-1"' in page
    assert 'id="item-2"' not in page


def test_the_edit_form_can_pick_another_day(client):
    client.post(f"/day/{TODAY}/plan", data={"text": "9:00 Gim"})
    client.put("/plan/1", data={"text": "9:00 Gym", "day": ""})
    assert "Gym" in client.get(f"/day/{TODAY}").text
    client.put("/plan/1", data={"text": "10:00 Gym", "day": str(LATER)})
    assert 'id="item-1"' not in client.get(f"/day/{TODAY}").text
    assert 'value="10:00 Gym"' in client.get(f"/day/{LATER}").text


def test_the_week_shows_interviews(client):
    client.post("/jobs", data={"company": "Contoso"})
    client.put("/jobs/1", data={"interview": f"{TODAY}T14:30"})
    assert "14:30 Interview at Contoso" in client.get(f"/calendar/week/{TODAY}").text
    use_modules(client, without="jobs")
    assert "Contoso" not in client.get(f"/calendar/week/{TODAY}").text


def test_a_week_also_shows_tasks_that_were_due(client):
    monday = date.today() - timedelta(days=date.today().weekday())
    client.post("/tasks", data={"title": "Pay the rent", "due": monday})
    page = client.get(f"/calendar/week/{monday}").text
    assert "Pay the rent" in page.split(f'id="items-{monday}"')[1].split("</ul>")[0]


def test_moving_an_item_says_where_it_went(client):
    today = date.today()
    client.post(f"/day/{today}/plan", data={"text": "Gym"})
    day = {"text": "Gym", "day": today + timedelta(days=1)}
    assert "Moved to tomorrow" in client.put("/plan/1", data=day).headers["hx-trigger"]
    assert "hx-trigger" not in client.put("/plan/1", data=day).headers
