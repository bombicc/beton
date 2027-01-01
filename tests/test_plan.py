from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta

import pytest
from sqlmodel import Session

from beton.database import open_database
from beton.preferences import data_dir
from beton.reading import read_day, read_plan
from beton.routes.today import get_unfinished

TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)
TOMORROW = TODAY + timedelta(days=1)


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
        ("Gym from 18:00 to 19:00", time(18), time(19), "Gym"),
        ("9:00 Book the 18:00", time(9), None, "Book the 18:00"),
        ("Pay 12.50 at the bank", None, None, "Pay 12.50 at the bank"),
        ("6-7pm Yoga", time(18), time(19), "Yoga"),
        ("11-1pm Lunch", None, None, "11-1pm Lunch"),
        ("at 6pm Drinks", time(18), None, "Drinks"),
        ("at home", None, None, "at home"),
        ("9 to do", None, None, "9 to do"),
        ("Gym at 7", time(19), None, "Gym"),
        ("Gym at 07", time(7), None, "Gym"),
        ("Dentist at 9", time(9), None, "Dentist"),
        ("Dinner at 20", time(20), None, "Dinner"),
        ("Run in the morning at 7", time(7), None, "Run in the morning"),
        ("Breakfast at 7", time(7), None, "Breakfast"),
        ("Wake up at 6", time(6), None, "Wake up"),
        ("Dinner at 8", time(20), None, "Dinner"),
        ("Bed at 11", time(23), None, "Bed"),
        ("Sleep at 12", None, None, "Sleep at 12"),
        ("Drinks in the evening at 9", time(21), None, "Drinks in the evening"),
        ("9:00 Look at 7", time(9), None, "Look at 7"),
        ("Look at 75", None, None, "Look at 75"),
    ],
)
def test_reading_times(text, start, end, title):
    item = read_plan(text, TODAY)
    assert (item.start, item.end, item.title) == (start, end, title)


NEXT_WEEK = TODAY + timedelta(days=7 - TODAY.weekday())
IN_THREE_DAYS = TODAY + timedelta(days=3)


@pytest.mark.parametrize(
    ("text", "words", "day"),
    [
        ("Dentist tomorrow 11:00", "Dentist 11:00", TOMORROW),
        ("Dentist tomorrow at 11", "Dentist at 11", TOMORROW),
        ("Run tomorrow morning at 7", "Run in the morning at 7", TOMORROW),
        ("11:00 Dentist tomorrow", "11:00 Dentist", TOMORROW),
        ("Tomorrow, 11:00 Dentist", "11:00 Dentist", TOMORROW),
        ("Gym TODAY 6-7pm", "Gym 6pm-7pm", TODAY),
        ("Drinks tomorrow night", "Drinks at night", TOMORROW),
        (f"Call mum on {IN_THREE_DAYS:%A}", "Call mum", IN_THREE_DAYS),
        (f"{IN_THREE_DAYS:%A} 9:00 Gym", "9:00 Gym", IN_THREE_DAYS),
        (f"Gym {TODAY:%A}", "Gym", TODAY),
        ("Swim tomorrow!", "Swim", TOMORROW),
        ("Tomorrow: swim", "swim", TOMORROW),
        ("Lunch next Monday", "Lunch", NEXT_WEEK),
        ("Lunch next Sunday", "Lunch", NEXT_WEEK + timedelta(days=6)),
        ("Slides for Monday", "Slides for Monday", None),
        ("Plan tomorrow", "Plan tomorrow", None),
        ("Black Friday", "Black Friday", None),
        ("Monday blues", "Monday blues", None),
        ("Slides due Monday", "Slides due Monday", None),
        ("Gym Monday and Friday", "Gym Monday and Friday", None),
        ("Gym Monday, Friday", "Gym Monday, Friday", None),
        ("Tomorrow and Friday off", "Tomorrow and Friday off", None),
        ("tomorrow", "tomorrow", None),
        ("next Monday", "next Monday", None),
        ("on Friday", "on Friday", None),
        ("tomorrow 11:00", "tomorrow 11:00", None),
        ("", "", None),
    ],
)
def test_reading_days(text, words, day):
    assert read_day(text, TODAY) == (words, day)


@pytest.mark.parametrize(
    "text",
    ["Party {}", "Party on {}", "{} Party", "{}: Party", "Party on Friday, {}", "Party on the {}"],
)
@pytest.mark.parametrize("written", ["{0.day} {0:%B}", "{0.day}th of {0:%b}", "{0.day} {0:%b %Y}"])
@pytest.mark.parametrize("days", [0, 3, 40, 330])
def test_reading_dates(text, written, days):
    day = TODAY + timedelta(days=days)
    assert read_day(text.format(written.format(day)), TODAY) == ("Party", day)


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("Party January 9", "Party"),
        ("Party jan 9 at 7", "Party at 7"),
        ("Party 9 January 20:00", "Party 20:00"),
        ("20:00 Party 9 Jan", "20:00 Party"),
        ("January 9, party", "party"),
        ("Party Sat 9 Jan", "Party"),
        ("Party 9. January", "Party"),
        ("Party Jan. 9", "Party"),
        ("Party at 8, 9 January", "Party at 8"),
    ],
)
def test_ways_to_write_a_date(text, words):
    found, day = read_day(text, TODAY)
    assert (found, day.month, day.day) == (words, 1, 9)


@pytest.mark.parametrize(
    "text",
    [
        "Slides for 9 January",
        "Trip 9 January to 12 January",
        "9 January to 12 January trip",
        "Trip 9 - 12 January",
        "Party 30 February",
        "Party 42 January",
        "March 5 km",
        "9 January",
        "Read the 9 January issue",
        "Meet Jan",
        "Gym 9, 12 January",
        "10 may be enough",
        "The 9 January issue",
        "Marching 9 marches",
    ],
)
def test_words_that_are_no_date(text):
    assert read_day(text, TODAY) == (text, None)


def test_a_month_can_be_a_name_or_a_word():
    assert read_day("Call April tomorrow", TODAY) == ("Call April", TOMORROW)
    assert read_day("Protest march tomorrow", TODAY) == ("Protest march", TOMORROW)


def test_a_date_that_is_over_is_the_one_next_year():
    yesterday = TODAY - timedelta(days=1)
    _, day = read_day(f"Party {yesterday:%d %B}", TODAY)
    assert day > TODAY and (day.month, day.day) == (yesterday.month, yesterday.day)


def test_a_date_with_a_year(client):
    assert read_day("Party 29 February 2028", TODAY) == ("Party", date(2028, 2, 29))
    later = TODAY.replace(year=TODAY.year + 1, day=1)
    text = f"Party {later:%d %B %Y}"
    answer = client.post(f"/day/{TODAY}/plan", data={"text": text})
    assert f"{later:%B %Y}" in answer.headers["HX-Trigger"]


@pytest.mark.parametrize("text", ["Send it by {}", "Send it due {}", "Send it, due by {}."])
def test_a_task_can_be_due_by_a_day(text):
    text = text.format(f"{IN_THREE_DAYS:%A}")
    words, day = read_day(text, TODAY, is_task=True)
    assert (words.rstrip(","), day) == ("Send it", IN_THREE_DAYS)


def test_a_weekday_is_the_first_one_from_the_open_day_on():
    later = TODAY + timedelta(days=10)
    for days in range(7):
        day = later + timedelta(days=days)
        assert read_day(f"Gym {day:%A}", later) == ("Gym", day)


def test_a_plan_for_tomorrow_goes_there(client):
    answer = client.post(f"/day/{TODAY}/plan", data={"text": "Dentist tomorrow 11:00"})
    assert "Added to tomorrow" in answer.headers["HX-Trigger"]
    assert 'id="item-1"' not in answer.text  # not in the open day
    assert f'id="square-{TOMORROW}"' in answer.text
    assert "<span>Dentist</span>" in client.get(f"/day/{TOMORROW}").text
    assert "HX-Trigger" not in client.post(f"/day/{TODAY}/plan", data={"text": "Gym"}).headers


def test_quick_add_leaves_the_open_day_open(client):
    values = {"text": "Swim tomorrow", "open": str(TOMORROW)}
    answer = client.post(f"/day/{TODAY}/plan", data=values)
    assert "<span>Swim</span>" in answer.text.split("</section>")[0]
    assert "Added to tomorrow" in answer.headers["HX-Trigger"]
    answer = client.post(f"/day/{TODAY}/plan", data={"text": "Read", "open": str(TOMORROW)})
    assert "<span>Read</span>" not in answer.text.split("</section>")[0]
    assert f'id="square-{TODAY}"' in answer.text


def test_the_past_keeps_your_words(client):
    page = client.post(f"/day/{YESTERDAY}/plan", data={"text": "Cook for tomorrow, tomorrow"}).text
    assert "Cook for tomorrow, tomorrow" in page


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


def add_undone(client, *plans):
    """What you add to a past day is done already, so it is unticked again."""
    for number, (title, day) in enumerate(plans, start=1):
        client.post(f"/day/{day}/plan", data={"text": title})
        client.post(f"/plan/{number}/done")


def test_unfinished_items_wait_for_a_week(client):
    friday, monday = date(2026, 12, 18), date(2026, 12, 21)
    add_undone(client, ("Swim", friday - timedelta(days=1)), ("Gym", friday), ("Read", friday))
    with Session(open_database(data_dir())) as database:
        unfinished = get_unfinished(database, monday)
        assert [item.title for item in unfinished] == ["Swim", "Gym", "Read"]
        assert get_unfinished(database, friday + timedelta(days=8)) == []


def test_what_you_planned_again_is_not_offered_twice(client):
    monday = date(2026, 12, 21)
    add_undone(client, ("Gym", monday - timedelta(days=3)), ("Read", monday - timedelta(days=3)))
    client.post(f"/day/{monday - timedelta(days=1)}/plan", data={"text": "Gym"})  # and it is done
    with Session(open_database(data_dir())) as database:
        assert [item.title for item in get_unfinished(database, monday)] == ["Read"]


def test_a_missed_weekly_thing_is_offered_even_if_you_looked_at_next_week(client):
    before = TODAY - timedelta(days=2)
    add_undone(client, ("Swim", before))
    client.put("/plan/1", data={"text": "Swim", "every": "weekly"})
    client.get(f"/day/{before + timedelta(days=7)}")
    assert "1 unfinished since" in client.get("/").text


def test_a_task_you_did_later_is_not_unfinished(client):
    client.post("/tasks", data={"title": "Send invoice"})
    client.post(f"/day/{TODAY}/plan/task/1")
    client.put("/plan/1", data={"text": "Send invoice", "day": str(YESTERDAY)})
    assert "1 unfinished yesterday" in client.get("/").text
    client.post("/tasks/1/done")
    assert "unfinished" not in client.get("/").text
    client.post("/tasks/1/done")  # not done after all
    assert "1 unfinished yesterday" in client.get("/").text


def test_it_says_since_when_something_is_unfinished(client):
    before = TODAY - timedelta(days=2)
    add_undone(client, ("Swim", before), ("Gym", YESTERDAY))
    page = client.get("/").text
    assert f"2 unfinished since {before:%A}" in page
    assert f"Swim <time>{before:%a}</time>" in page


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
