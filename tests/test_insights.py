import re
from datetime import date, timedelta

import pytest
from sqlmodel import Session

from beton import insights
from beton.database import open_database
from beton.jobs import move_to_stage
from beton.preferences import data_dir
from beton.tables import Application, HabitCheck, PlanItem, Score, Sleep

TODAY = date.today()


@pytest.fixture
def database(client):
    with Session(open_database(data_dir())) as session:
        yield session


def test_plan_items_done_by_week(database):
    monday = TODAY - timedelta(days=TODAY.weekday())
    for day in (monday, monday, monday - timedelta(weeks=1), monday - timedelta(weeks=20)):
        database.add(PlanItem(day=day, title="Study", done=True))
    database.commit()
    plans = insights.plan_per_day(database)
    assert [week.done for week in insights.by_week(plans)][-2:] == [1, 2]


def test_a_week_shows_what_was_planned_too(database):
    database.add(PlanItem(day=TODAY, title="Study", done=True))
    database.add(PlanItem(day=TODAY, title="Gym"))
    database.commit()
    week = insights.by_week(insights.plan_per_day(database))[-1]
    assert (week.done, week.planned) == (1, 2)


def test_charts_wait_until_something_is_finished(client):
    client.post(f"/day/{TODAY}/plan", data={"text": "Study"})
    assert "Done each week" not in client.get("/insights").text
    client.post("/plan/1/done")
    assert "Done each week" in client.get("/insights").text


def test_weekdays_wait_for_a_day_that_is_over(client):
    for day in (TODAY, TODAY - timedelta(days=1)):
        assert "Best weekdays" not in client.get("/insights").text
        client.post(f"/day/{day}/plan", data={"text": "Study"})
        client.post(f"/plan/{1 if day == TODAY else 2}/done")
    assert "Best weekdays" in client.get("/insights").text


def test_weekdays_show_how_much_of_the_plan_got_done(database):
    monday = TODAY - timedelta(days=TODAY.weekday(), weeks=1)
    for done in (True, True, True, False):
        database.add(PlanItem(day=monday, title="Study", done=done))
    database.commit()
    [bar] = insights.by_weekday(insights.plan_per_day(database))
    assert (bar.label, bar.value) == ("Monday", 75)


def test_plan_followed_ignores_today(database):
    yesterday = TODAY - timedelta(days=1)
    database.add(PlanItem(day=yesterday, title="Study", done=True))
    database.add(PlanItem(day=yesterday, title="Gym"))
    database.add(PlanItem(day=TODAY, title="Read"))
    database.commit()
    assert insights.plan_followed(database) == 50


def test_job_results(database):
    for company in ("Northwind", "Contoso", "Fabrikam"):
        move_to_stage(database, Application(company=company), "Applied")
    job = database.get(Application, 1)
    job.applied_on = TODAY - timedelta(days=6)
    move_to_stage(database, job, "Interview")
    move_to_stage(database, job, "Rejected")
    bars, days = insights.job_results(database)
    assert {bar.label: bar.value for bar in bars} == {
        "Applied": 3,
        "Got a reply": 1,
        "Interview": 1,
        "Offer": 0,
    }
    assert days == 6


def test_moving_a_job_back_undoes_the_reply(database):
    job = Application(company="Northwind")
    for stage in ("Applied", "Rejected", "Applied"):
        move_to_stage(database, job, stage)
    assert insights.job_results(database)[0][1].value == 0


def rate(database, ago, sleep, mood):
    day = TODAY - timedelta(days=ago)
    database.add(Sleep(day=day, hours=sleep))
    database.add(Score(day=day, rating="Mood", score=mood))
    database.commit()


def test_ratings_are_compared_only_with_enough_days(database):
    for ago in range(19):
        rate(database, ago, *((8, 5) if ago < 10 else (5, 2)))
    assert insights.what_goes_together(database) == {}

    rate(database, 19, 5, 2)
    [found] = insights.what_goes_together(database)["7 hours of sleep or more"].values()
    assert (found.with_it, found.without, found.change) == (5, 2, 3)


def test_the_best_weekday_stands_out(client):
    monday = TODAY - timedelta(days=TODAY.weekday(), weeks=1)
    for day in (monday, monday + timedelta(days=1)):  # what you add to the past is done
        client.post(f"/day/{day}/plan", data={"text": "Study"})
    best = '<li class="best"><b>100%</b>'
    assert best not in client.get("/insights").text
    client.post("/plan/2/done")
    assert client.get("/insights").text.count(best) == 1


@pytest.mark.parametrize(
    ("with_it", "without", "shade"), [(3.3, 3, "level-1"), (5, 1, "level-5"), (2, 3, "lower")]
)
def test_a_bigger_difference_is_darker(with_it, without, shade):
    assert insights.Difference(with_it, without).shade == shade


def test_days_before_a_habit_began_are_not_compared(database):
    for ago in range(40):
        rate(database, ago, 8, 3)
    for ago in range(10):
        database.add(HabitCheck(day=TODAY - timedelta(days=ago), habit="Read"))
    database.commit()
    assert insights.what_goes_together(database) == {}


def test_what_makes_no_difference_is_left_out(database):
    for ago in range(40):
        rate(database, ago, 8 if ago % 2 else 5, 3)
    assert insights.what_goes_together(database) == {}


def test_going_back_shows_the_same_graph(client):
    client.post(f"/day/{date.today()}/habit", data={"habit": "Read"})
    client.put(f"/day/{date.today()}/rating", data={"rating": "Mood", "score": 4})
    trends = client.get("/insights").text
    read = re.search(r'name="picked" value="([^"]+)" ><strong>Read<', trends)[1]
    answer = client.get("/insights/trends/year", params={"picked": read})
    page = client.get(answer.headers["HX-Replace-Url"]).text
    assert "<h3>Read</h3>" in page
    assert re.search(r'id="span-year"[^>]*aria-pressed="true"', page)
