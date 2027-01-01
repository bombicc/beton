import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest

TODAY = date.today()
MONDAY = TODAY + timedelta(days=7 - TODAY.weekday())  # the next one


class Planner:
    """Uses the plan the way the page does."""

    def __init__(self, client):
        self.client = client

    def items(self, day) -> dict[str, int]:
        """The ids of a day's items by their text, such as "09:00 Gym"."""
        page = self.client.get(f"/day/{day}", headers={"HX-Request": "true"}).text
        rows = re.findall(r'hx-put="/plan/(\d+)">\s*<input[^>]* value="([^"]*)"', page)
        assert len(rows) == len(dict(rows)), "an item is there twice"
        return {text: int(item) for item, text in rows}

    def add(self, day, text) -> int:
        self.client.post(f"/day/{day}/plan", data={"text": text})
        return self.items(day)[text]

    def change(self, item, text, every=None, later=True, **more):
        data = {"text": text, "later": later} | ({"every": every} if every else {}) | more
        assert self.client.put(f"/plan/{item}", data=data).status_code == 200

    def days(self, text, first=MONDAY, count=14) -> list[int]:
        """Which of the days have an item, counted from the first."""
        return [n for n in range(count) if text in self.items(first + timedelta(days=n))]


@pytest.fixture
def planner(client):
    return Planner(client)


def day(number):
    return MONDAY + timedelta(days=number)


@pytest.mark.parametrize(
    ("chosen_on", "every", "expected"),
    [
        (0, "daily", list(range(14))),
        (2, "weekly", [2, 9]),
        (3, "weekdays", [3, 4, 7, 8, 9, 10, 11]),
        (5, "weekdays", [5, 7, 8, 9, 10, 11]),  # chosen on a Saturday, starts on Monday
    ],
)
def test_items_come_back(planner, chosen_on, every, expected):
    planner.change(planner.add(day(chosen_on), "09:00 Gym"), "09:00 Gym", every)
    assert planner.days("09:00 Gym") == expected


def test_a_month_shows_what_repeats(client, planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "daily")
    later = MONDAY.replace(day=1) + timedelta(days=70)
    assert "1 planned" in client.get(f"/calendar/{later.year}/{later.month}").text


def test_a_removed_day_stays_away(client, planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "daily")
    client.delete(f"/plan/{planner.items(day(3))['Gym']}")
    planner.add(day(3), "Something new")  # may get the id of the removed item
    planner.change(planner.items(day(1))["Gym"], "Swim")
    assert planner.days("Gym", count=6) == [0]
    assert planner.days("Swim", count=6) == [1, 2, 4, 5]
    assert planner.days("Something new", count=6) == [3]


def test_a_new_item_on_a_skipped_day_is_on_its_own(client, planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "daily")
    skipped = planner.items(day(50))["Gym"]
    client.delete(f"/plan/{skipped}")
    new = planner.add(day(50), "Dentist")
    assert new != skipped
    assert "this day only" not in client.get(f"/day/{day(50)}").text

    planner.change(new, "Doctor", "never")
    assert planner.days("Gym", first=day(48), count=5) == [0, 1, 3, 4]
    assert planner.days("Doctor", first=day(48), count=5) == [2]


def test_changes_leave_earlier_and_ticked_days_alone(client, planner):
    planner.change(planner.add(MONDAY, "09:00 Gym"), "09:00 Gym", "daily")
    client.post(f"/plan/{planner.items(day(5))['09:00 Gym']}/done")
    planner.change(planner.items(day(3))["09:00 Gym"], "10:00 Gym")
    assert planner.days("09:00 Gym", count=8) == [0, 1, 2, 5]
    assert planner.days("10:00 Gym", count=8) == [3, 4, 6, 7]

    planner.change(planner.items(day(4))["10:00 Gym"], "10:00 Gym", "weekly")
    assert planner.days("10:00 Gym") == [3, 4, 11]

    planner.change(planner.items(day(3))["10:00 Gym"], "10:00 Run")  # isn't part of it any more
    assert planner.days("10:00 Gym") == [4, 11]


def test_saving_an_old_day_unchanged_keeps_later_changes(planner):
    first = planner.add(MONDAY, "Gym")
    planner.change(first, "Gym", "daily")
    planner.change(planner.items(day(2))["Gym"], "Swim", "daily")
    planner.change(first, "Gym", "daily")
    assert planner.days("Swim", count=5) == [2, 3, 4]


def test_stopping_keeps_the_day_itself(client, planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "daily")
    client.post(f"/plan/{planner.items(day(6))['Gym']}/done")
    planner.change(planner.items(day(2))["Gym"], "Gym", "never")
    assert planner.days("Gym") == [0, 1, 2, 6]
    assert "daily" not in client.get(f"/day/{MONDAY}").text.split('id="plan"')[1].split("<form")[0]


def test_unfinished_items_are_offered_only_if_they_did_not_come_back(client, planner):
    yesterday = TODAY - timedelta(days=1)
    daily, weekly = planner.add(yesterday, "Stretch"), planner.add(yesterday, "Gym")
    for item, text, every in [(daily, "Stretch", "daily"), (weekly, "Gym", "weekly")]:
        client.post(f"/plan/{item}/done")  # what you add to a past day is done already
        planner.change(item, text, every)
    assert "1 unfinished yesterday" in client.get("/").text
    client.delete(f"/plan/{planner.items(TODAY)['Stretch']}")
    assert "1 unfinished yesterday" in client.get("/").text

    client.post(f"/day/{TODAY}/plan/again/{weekly}")
    assert planner.days("Gym", first=yesterday, count=9) == [0, 1, 7]


def test_items_from_tasks_do_not_repeat(client, planner):
    client.post("/tasks", data={"title": "Pay the rent"})
    client.post(f"/day/{MONDAY}/plan/task/1")
    item = planner.items(MONDAY)["Pay the rent"]
    assert 'name="every"' not in client.get(f"/day/{MONDAY}").text
    planner.change(item, "Pay the rent", "daily")
    assert planner.days("Pay the rent") == [0]


def test_pages_opened_together_add_an_item_once(client, planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "daily")
    pages = [f"/day/{day(20)}", f"/calendar/{day(20).year}/{day(20).month}"] * 8
    with ThreadPoolExecutor(8) as pool:
        assert {page.status_code for page in pool.map(client.get, pages)} == {200}
    assert planner.days("Gym", first=day(14), count=10) == list(range(10))


def test_moving_one_day_leaves_the_others_alone(client, planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "weekly")
    client.post(f"/plan/{planner.items(day(7))['Gym']}/move", data={"day": day(9)})
    assert planner.days("Gym", count=22) == [0, 9, 14, 21]

    week = client.get(f"/calendar/week/{day(16)}").text
    assert week.count("Gym") == 1
    third = planner.items(day(14))["Gym"]
    planner.change(third, "Swim", "weekly", later=False, day=day(15))
    assert planner.days("Swim", count=29) == [15]
    assert planner.days("Gym", count=29) == [0, 9, 21, 28]


@pytest.mark.parametrize(("new_day", "expected"), [(8, [0, 8, 15, 22]), (14, [0, 14, 21, 28])])
def test_a_weekly_item_can_get_another_weekday(planner, new_day, expected):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "weekly")
    planner.days("Gym", count=29)
    planner.change(planner.items(day(7))["Gym"], "Gym", "weekly", day=day(new_day))
    assert planner.days("Gym", count=29) == expected


def test_a_change_for_one_day_only(planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "daily")
    planner.change(planner.items(day(2))["Gym"], "Gym with Ana", "daily", later=False)
    assert planner.days("Gym", count=5) == [0, 1, 3, 4]
    planner.change(planner.items(day(1))["Gym"], "Swim", "daily")
    assert planner.days("Swim", count=5) == [1, 3, 4]
    assert planner.days("Gym with Ana", count=5) == [2]  # your own words stay
    planner.change(planner.items(day(1))["Swim"], "Swim", "never", later=False)
    assert planner.days("Swim", count=5) == [1]
    assert planner.days("Gym with Ana", count=5) == [2]


@pytest.mark.parametrize(
    ("every", "expected"), [("daily", [0, 3, 4, 5, 6, 7, 8, 9]), ("weekly", [0, 7])]
)
def test_what_repeats_from_a_past_day_on_starts_today(planner, every, expected):
    first = TODAY - timedelta(days=3)
    item = planner.add(first, "Gym")
    planner.change(item, "Gym", every)
    assert planner.days("Gym", first=first, count=10) == expected
    planner.change(item, "Swim", every)
    assert planner.days("Swim", first=first, count=10) == expected


def test_another_rhythm_is_always_for_the_days_after_too(planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "daily")
    planner.change(planner.items(day(1))["Gym"], "Swim", "weekly", later=False)
    assert planner.days("Gym") == [0]
    assert planner.days("Swim") == [1, 8]


def test_an_item_follows_only_its_new_repeat(planner):
    planner.change(planner.add(MONDAY, "Gym"), "Gym", "daily")
    third = planner.items(day(2))["Gym"]
    planner.client.post(f"/plan/{third}/done")
    planner.change(planner.items(MONDAY)["Gym"], "Gym", "weekly")  # the ticked one stays
    planner.client.post(f"/plan/{third}/done")
    planner.change(third, "Gym", "daily")
    planner.change(planner.items(MONDAY)["Gym"], "Gym", "never")
    assert planner.days("Gym", count=5) == [0, 2, 3, 4]


def test_the_calendar_follows_a_change_of_rhythm(client, planner):
    page = client.put(
        f"/plan/{planner.add(MONDAY, 'Gym')}", data={"text": "Gym", "every": "daily"}
    ).text
    for later in range(7):
        assert "Gym" in page.split(f'id="items-{day(later)}"')[1].split("</ul>")[0]
