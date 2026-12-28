from datetime import date, timedelta

import pytest
from conftest import use_modules
from sqlmodel import Session

from beton import insights
from beton.database import open_database
from beton.jobs import move_to_stage
from beton.preferences import data_dir
from beton.tables import Application, DayRating, HabitCheck, PlanItem

TODAY = date.today()


@pytest.fixture
def database(client):
    with Session(open_database(data_dir())) as session:
        yield session


def test_goals_fill_in_from_what_you_record(client):
    client.post("/insights/goals", data={"measure": "plan", "period": "week", "target": 2})
    client.post(f"/day/{TODAY}/plan", data={"text": "Study"})
    assert "0 of 2" in client.get("/insights").text
    client.post("/plan/1/done")
    assert "1 of 2" in client.get("/insights").text


def test_own_goals_are_ticked_by_hand(client):
    goal = {"measure": "own", "period": "month", "title": "Finish portfolio"}
    client.post("/insights/goals", data=goal)
    assert 'aria-pressed="true"' in client.post("/insights/goals/1/done").text
    assert 'aria-pressed="false"' in client.post("/insights/goals/1/done").text
    assert "Finish portfolio" not in client.delete("/insights/goals/1").text


def test_goals_without_a_name_or_measure_are_rejected(client):
    for goal in ({"measure": "own", "title": " "}, {"measure": "other"}):
        data = goal | {"period": "week"}
        assert client.post("/insights/goals", data=data).status_code == 422


def test_goals_of_a_hidden_module_are_hidden(client):
    client.post("/insights/goals", data={"measure": "applications", "period": "week"})
    use_modules(client, without="jobs")
    assert "Applications sent" not in client.get("/insights").text


def test_plan_items_done_by_week(database):
    monday = TODAY - timedelta(days=TODAY.weekday())
    for day in (monday, monday, monday - timedelta(weeks=1), monday - timedelta(weeks=20)):
        database.add(PlanItem(day=day, title="Study", done=True))
    database.commit()
    plans = insights.plan_per_day(database)
    assert [bar.value for bar in insights.by_week(plans)][-2:] == [1, 2]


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
    assert (bar.label, bar.value) == ("Mon", 75)


def test_goals_can_be_changed_and_reached_once(client):
    client.post("/insights/goals", data={"measure": "plan", "period": "once", "target": 5})
    assert "0 of 6" in client.put("/insights/goals/1", data={"target": 6}).text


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
    database.add(DayRating(day=TODAY - timedelta(days=ago), sleep=sleep, mood=mood))
    database.commit()


def test_mood_is_compared_only_with_enough_days(database):
    for ago in range(19):
        rate(database, ago, *((8, 5) if ago < 10 else (5, 2)))
    assert insights.what_goes_with_mood(database) == {}

    rate(database, 19, 5, 2)
    [bars] = insights.what_goes_with_mood(database)["Mood"]
    assert [(bar.label, bar.value) for bar in bars] == [
        ("7 hours of sleep or more, 10 days", 5),
        ("Less than 7 hours, 10 days", 2),
    ]


def test_days_before_a_habit_began_are_not_compared(database):
    for ago in range(40):
        rate(database, ago, 8, 3)
    for ago in range(10):
        database.add(HabitCheck(day=TODAY - timedelta(days=ago), habit="Read"))
    database.commit()
    assert insights.what_goes_with_mood(database) == {}


def test_what_makes_no_difference_is_left_out(database):
    for ago in range(40):
        rate(database, ago, 8 if ago % 2 else 5, 3)
    assert insights.what_goes_with_mood(database) == {}
