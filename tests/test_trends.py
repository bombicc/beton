from datetime import date, timedelta

import pytest

from beton.habits import done_or_not
from beton.preferences import change_preferences
from beton.trends import HABIT, RATING, Trend

TODAY = date.today()


def days_ago(number):
    return TODAY - timedelta(days=number)


def tick(client, habit, *days):
    for ago in days:
        client.post(f"/day/{days_ago(ago)}/habit", data={"habit": habit})


def names(client, span="month"):
    page = client.get(f"/insights/trends/{span}").text
    return [part.split("</strong>")[0] for part in page.split("<strong>")[1:]]


def test_everything_you_use_has_its_own_graph(client):
    habits = ["Read", "Call mum & dad", "Zazen", "No sugar", "Piano"]
    change_preferences(habits=habits, ratings=["Mood"])
    for habit in habits[:4]:
        tick(client, habit, 0, 1)
    client.put(f"/day/{TODAY}/rating", data={"rating": "Mood", "score": 4})
    client.put(f"/day/{TODAY}/sleep", data={"hours": 7.5})
    assert names(client) == ["Mood", "Slept", "Read", "Call mum &amp; dad", "Zazen", "No sugar"]


def test_the_one_you_pick_is_shown_large(client):
    tick(client, "Read", 0)
    client.put(f"/day/{TODAY}/rating", data={"rating": "Mood", "score": 4})
    client.put(f"/day/{TODAY}/sleep", data={"hours": 7.5})
    large = {
        "": "<h3>Mood</h3>",
        "sleep": "7.5 hours on average",
        "habit Read": "<h3>Read</h3>",
        "habit Gone": "<h3>Mood</h3>",
    }
    for id, text in large.items():
        assert text in client.get("/insights/trends/month", params={"picked": id}).text


def test_a_longer_span_shows_older_days(client):
    client.put(f"/day/{days_ago(60)}/rating", data={"rating": "Mood", "score": 2})
    assert names(client) == []
    assert f"/day/{days_ago(60)}" in client.get("/insights/trends/quarter").text
    assert names(client, "year") == ["Mood"]
    assert client.get("/insights/trends/century").status_code == 422


def test_a_habit_counts_from_the_day_it_began():
    done = {days_ago(3), days_ago(1)}
    assert done_or_not(done) == {days_ago(3): 1, days_ago(2): 0, days_ago(1): 1}
    assert Trend("", "Read", done_or_not(done), "month", HABIT, "").average.startswith("4.7")


def mood(values, span="month"):
    return Trend("mood", "Mood", values, span, RATING, "on average")


@pytest.mark.parametrize(("empty", "curves"), [(range(0), 1), (range(8, 20), 2)])
def test_the_curve_stops_where_nothing_was_written(empty, curves):
    values = {days_ago(number): 3 for number in range(30) if number not in empty}
    assert len(mood(values).curves) == curves


@pytest.mark.parametrize(
    ("before", "now", "change"),
    [(3, 4, "up from 3 before"), (4, 2, "down from 4 before"), (3, 3, "the same as before")],
)
def test_it_is_compared_with_the_time_before(before, now, change):
    values = {days_ago(number): now if number < 30 else before for number in range(60)}
    assert mood(values).change == change
    assert mood({day: value for day, value in values.items() if day > days_ago(33)}).change == ""


def test_a_year_has_a_bar_for_each_week():
    bars = mood({days_ago(0): 5, days_ago(1): 2}, "year").bars
    assert len(bars) == 52
    assert (bars[-1].height, bars[-1].label, bars[0]) == (70, "3.5", None)


def test_a_habit_has_weeks_sooner_because_a_day_is_only_yes_or_no():
    done = {days_ago(number): int(number < 5) for number in range(7)}
    habit = Trend("", "Read", done, "quarter", HABIT, "")
    assert (len(habit.bars), habit.bars[-1].label) == (13, "5 of 7 days")


def test_graphs_go_with_the_habits_module(client):
    assert "Over time" in client.get("/insights").text
    change_preferences(disabled_modules={"habits"})
    assert "Over time" not in client.get("/insights").text
