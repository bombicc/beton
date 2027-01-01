import re
from datetime import date, timedelta
from itertools import pairwise

import pytest

from beton import your_year
from beton.habits import done_or_not
from beton.preferences import change_preferences
from beton.your_year import HABIT, PLAN, RATING, Year, this_monday

TODAY = date.today()


def days_ago(number):
    return TODAY - timedelta(days=number)


def tick(client, habit, *days):
    for ago in days:
        client.post(f"/day/{days_ago(ago)}/habit", data={"habit": habit})


def plan(client, ago, done):
    """A day with two things in the plan. What you add to the past is done, today's is not."""
    for number in range(2):
        page = client.post(f"/day/{days_ago(ago)}/plan", data={"text": "Study"}).text
        latest = max(int(id) for id in re.findall(r"/plan/(\d+)/done", page))
        if (number < done) != (ago > 0):
            client.post(f"/plan/{latest}/done")


def shown(client, show=""):
    return client.get("/insights", params={"show": show}).text


def choices(client):
    menu = shown(client).split('aria-label="What to show"')[1].split("</nav>")[0]
    return re.findall(r">([^<]+)</a>", menu)


def test_everything_you_use_has_its_own_year(client):
    habits = ["Read", "Call mum & dad", "Piano"]
    change_preferences(habits=habits, ratings=["Mood"])
    for habit in habits[:2]:
        tick(client, habit, 0, 1)
    client.put(f"/day/{TODAY}/rating", data={"rating": "Mood", "score": 4})
    client.put(f"/day/{TODAY}/sleep", data={"hours": 7.5})
    assert choices(client) == ["Mood", "Slept", "Read", "Call mum &amp; dad"]
    plan(client, 1, done=1)
    assert choices(client)[0] == "Plan"
    change_preferences(disabled_modules={"habits"})
    assert "Mood" not in shown(client)


def test_the_address_says_what_is_shown(client):
    tick(client, "Read", *range(7))
    for ago in range(7):
        client.put(f"/day/{days_ago(ago)}/rating", data={"rating": "Mood", "score": 4})
        client.put(f"/day/{days_ago(ago)}/sleep", data={"hours": 7.5})
    for show, sentence in {
        "": "Mood is 4.0 of 5 on average.",
        "sleep": "You sleep 7.5 hours on average.",
        "habit Read": "Read: 7.0 days a week on average.",
        "habit Gone": "Mood is 4.0 of 5 on average.",
    }.items():
        assert f"<h3>{sentence}</h3>" in shown(client, show)


def test_a_few_days_are_not_an_average(client):
    plan(client, 1, done=2)
    page = shown(client)
    assert "<b>1</b> day with a plan so far" in page
    assert "<h3>1 day so far</h3>" in page
    assert "100%" not in page.split('class="averages"')[1].split("</div>")[0]
    tick(client, "Read", 5)  # five days without it came after
    assert "<h3>1 day so far</h3>" in shown(client, "habit Read")


def test_a_few_days_in_many_weeks_are_not_an_average(client):
    for week in range(5):
        plan(client, 7 * week, done=1)
    assert "Average" not in shown(client)


def test_your_plan_has_the_colours_of_the_calendar(client):
    for ago in range(1, 8):
        plan(client, ago, done=1)
    plan(client, 0, done=0)  # today isn't over, so it doesn't count yet
    page = shown(client)
    assert "you finish 50% of your plan" in page
    assert "<b>50%</b> of your plan done in the last 4 weeks" in page
    yesterday = page.split(f'href="/day/{days_ago(1)}"')[0].rsplit("<a ", 1)[1]
    assert 'style="--shade: 50%"' in yesterday


def test_without_anything_it_says_what_will_come(client):
    assert "It appears here once" in shown(client)
    assert "Nothing planned lately" in shown(client)


def year(values, scale=RATING):
    return Year("", "Mood", values, [], scale)


def each_week(*scores):
    """The same score on every day of a week, the last one in this week."""
    first = this_monday() - timedelta(weeks=len(scores) - 1)
    days = {
        first + timedelta(weeks=week, days=number): score
        for week, score in enumerate(scores)
        for number in range(7)
    }
    return {day: score for day, score in days.items() if day <= TODAY}


def test_a_year_ends_with_this_week():
    weeks = year(each_week(3, 5)).weeks
    assert len(weeks) == your_year.WEEKS
    assert [week and week.label for week in weeks[-3:]] == [None, "3.0", "5.0"]
    assert your_year.days_shown()[-1] == TODAY
    assert your_year.days_shown()[0].weekday() == 0


def test_better_weeks_stand_above_the_average():
    mood = year(each_week(2, 2, 4, 4, 4, 4))
    low, high = mood.height(2), mood.height(4)
    assert 0 <= low < mood.height(mood.average) < high <= 100


def test_small_changes_do_not_look_big():
    mood = year(each_week(3, 3, 3, 3, 3.1))
    assert mood.height(3.1) - mood.height(3) == pytest.approx(5)
    assert year(each_week(3, 3)).height(3) == 50


@pytest.mark.parametrize(
    ("scores", "words"),
    [
        ((2, 2, 4, 4, 4, 4), "The last 4 weeks: 4.0, above your average"),
        ((4, 4, 2, 2, 2, 2), "The last 4 weeks: 2.0, below your average"),
        ((3, 3, 3, 3, 3), "The last 4 weeks: 3.0, just like your average."),
        ((3, 3, None, None, None, None), ""),
    ],
)
def test_the_last_weeks_are_compared_with_your_average(scores, words):
    values = {day: score for day, score in each_week(*scores).items() if score}
    assert year(values).lately.startswith(words)
    assert bool(year(values).lately) == bool(words)


def test_the_best_weekday_needs_some_weeks():
    def only_mondays(weeks):
        values = each_week(*[50] * weeks)
        return values | {day: 100 for day in values if day.weekday() == 0}

    assert "best day" not in year(only_mondays(2), PLAN).sentence
    assert "Monday is your best day." in year(only_mondays(8), PLAN).sentence
    assert "best day" not in year(each_week(*[50] * 8), PLAN).sentence


def test_a_habit_counts_from_the_day_it_began():
    done = {days_ago(3), days_ago(1)}
    assert done_or_not(done) == {days_ago(3): 1, days_ago(2): 0, days_ago(1): 1}
    done = {days_ago(7), days_ago(1)}
    assert "2.0 days a week" in year(done_or_not(done), HABIT).sentence


def test_a_week_of_a_habit_is_written_in_days():
    monday = this_monday() - timedelta(weeks=1)
    done = {monday + timedelta(days=number) for number in (0, 2, 6)}
    values = {monday + timedelta(days=number): 0 for number in range(7)} | dict.fromkeys(done, 1)
    assert year(values, HABIT).weeks[-2].label == "3 of 7 days"


def test_each_month_has_a_name():
    columns = your_year.month_columns()
    assert len(columns) in (12, 13)
    places = list(columns)
    assert all(later - earlier > 2 for earlier, later in pairwise(places))
