from datetime import date, timedelta

import pytest
from sqlmodel import Session

from beton import insights
from beton.database import open_database
from beton.jobs import move_to_stage
from beton.preferences import data_dir
from beton.tables import Application, HabitCheck, Score, Sleep

TODAY = date.today()


@pytest.fixture
def database(client):
    with Session(open_database(data_dir())) as session:
        yield session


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


def test_a_difference_is_written_out(client, database):
    for ago in range(20):
        rate(database, ago, *((8, 5) if ago < 10 else (5, 2)))
    page = client.get("/insights").text
    assert "Mood is <b>3 higher</b>" in page or "Mood is <b>3.0 higher</b>" in page


def test_the_first_day_is_not_over_yet(client):
    assert "Nothing planned lately" in client.get("/insights").text
    client.post(f"/day/{date.today()}/plan", data={"text": "Gym"})
    assert "Today counts once it is over" in client.get("/insights").text
