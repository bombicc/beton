from datetime import date, timedelta

import pytest

from beton.preferences import change_preferences
from beton.trends import Scale, done_or_not, draw_lines

TODAY = date.today()


def days_ago(number):
    return TODAY - timedelta(days=number)


def tick(client, habit, *days):
    for ago in days:
        client.post(f"/day/{days_ago(ago)}/habit", data={"habit": habit})


def test_everything_you_use_has_its_own_graph(client):
    names = ["Read", "Call mum & dad", "Zazen", "No sugar", "Piano"]
    change_preferences(habits=names, energy=False)
    for name in names[:4]:
        tick(client, name, 0, 1)
    client.put(f"/day/{TODAY}/ratings", data={"mood": 4, "sleep": 7.5})
    page = client.get("/insights/trends/month").text
    shown = [part.split("</h3>")[0] for part in page.split("<h3>")[1:]]
    assert shown == ["Mood", "Slept", "Read", "Call mum &amp; dad", "Zazen", "No sugar"]
    assert "7.5 h on average" in page


def test_a_longer_span_shows_older_days(client):
    client.put(f"/day/{days_ago(60)}/ratings", data={"mood": 2})
    assert "Mood" not in client.get("/insights/trends/month").text
    assert f"/day/{days_ago(60)}" in client.get("/insights/trends/quarter").text
    assert "Mood" in client.get("/insights/trends/year").text
    assert client.get("/insights/trends/century").status_code == 422


def test_a_habit_counts_from_the_day_it_began(client):
    tick(client, "Read", 3, 1)
    assert done_or_not({days_ago(3), days_ago(1)}) == {
        days_ago(3): 1,
        days_ago(2): 0,
        days_ago(1): 1,
    }
    assert "4.7 days a week" in client.get("/insights/trends/month").text


@pytest.mark.parametrize(("empty", "lines"), [(range(0), 1), (range(8, 20), 2)])
def test_the_line_stops_where_nothing_was_written(empty, lines):
    values = {days_ago(number): 3 for number in range(30) if number not in empty}
    assert len(draw_lines(values, "month", Scale(1, 5, str))) == lines


def test_graphs_go_with_the_habits_module(client):
    assert "Over time" in client.get("/insights").text
    change_preferences(disabled_modules={"habits"})
    assert "Over time" not in client.get("/insights").text
