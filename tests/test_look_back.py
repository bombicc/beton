from datetime import date, timedelta

import pytest
from sqlmodel import Session

from beton import look_back
from beton.database import open_database
from beton.look_back import Period, tell_story
from beton.preferences import change_preferences, data_dir
from beton.tables import (
    Application,
    HabitCheck,
    JournalPage,
    PlanItem,
    Score,
    Sleep,
    StageChange,
    Task,
)

MAY = Period(2025, 5)
YEAR = Period(2025)


@pytest.fixture
def database(client):
    with Session(open_database(data_dir())) as session:
        yield session


def do(database, day, times=1, done=True):
    for _ in range(times):
        database.add(PlanItem(day=day, title="Secret plan", done=done))
    database.commit()


def do_on_days(database, first, count):
    for number in range(count):
        do(database, first + timedelta(days=number))


def story(database, period):
    return {screen["kind"]: screen for screen in tell_story(database, period)}


def test_nothing_done_has_no_story(client, database):
    do(database, date(2025, 5, 1), done=False)
    assert tell_story(database, MAY) == []
    assert "Nothing to look back on in May yet" in client.get("/look-back/2025/5").text


def test_one_day_is_enough_for_a_short_story(client, database):
    do(database, date(2025, 5, 1))
    assert list(story(database, MAY)) == ["opening", "days", "done", "wall"]
    assert client.get("/look-back/2025/5").status_code == 200


def test_only_counts_the_time_you_ask_for(database):
    for day in (date(2025, 4, 30), date(2025, 5, 1), date(2025, 5, 31), date(2025, 6, 1)):
        do(database, day)
    assert story(database, MAY)["done"]["count"] == 2
    assert story(database, YEAR)["done"]["count"] == 4
    assert story(database, MAY)["days"] == {"kind": "days", "count": 2, "of": 31}


def test_finds_the_fullest_day_and_the_longest_streak(database):
    for number in (1, 2, 10, 11, 12, 13, 20):
        do(database, date(2025, 5, number))
    do(database, date(2025, 5, 20), times=4)
    screens = story(database, MAY)
    assert screens["day"] == {"kind": "day", "count": 5, "weekday": "Tuesday", "date": "20 May"}
    assert screens["streak"] == {
        "kind": "streak",
        "count": 4,
        "first": "10 May",
        "last": "13 May",
    }


def test_a_best_weekday_has_to_stand_out(database):
    for number in range(5, 12):  # Monday to Sunday
        do(database, date(2025, 5, number))
    assert "weekday" not in story(database, MAY)
    do(database, date(2025, 5, 12), times=3)
    assert story(database, MAY)["weekday"]["name"] == "Monday"


def test_the_fullest_month_is_only_told_for_a_year(database):
    do(database, date(2025, 3, 1))
    do(database, date(2025, 5, 1), times=2)
    month = story(database, YEAR)["month"]
    assert (month["name"], month["count"], len(month["levels"])) == ("May", 2, 31)
    assert "month" not in story(database, MAY)


def test_habits_ratings_sleep_and_what_goes_together(database):
    do(database, date(2025, 5, 1))
    for number in range(1, 31):
        day, exercised = date(2025, 5, number), number % 2 == 0
        if exercised:
            database.add(HabitCheck(day=day, habit="Exercise"))
        database.add(Score(day=day, rating="Mood", score=4 if exercised else 2))
        database.add(Sleep(day=day, hours=8 if number > 10 else 6))
    database.commit()
    screens = story(database, MAY)
    [exercise] = screens["habits"]["rows"]
    assert (exercise["name"], exercise["count"], exercise["days"][:4]) == (
        "Exercise",
        15,
        [0, 1, 0, 1],
    )
    assert screens["ratings"]["rows"][0]["average"] == 3
    assert (screens["sleep"]["good"], screens["sleep"]["nights"]) == (20, 30)
    assert screens["together"]["group"] == "Exercise"
    assert (screens["together"]["with"], screens["together"]["without"]) == (4, 2)


def test_leaves_out_modules_that_are_off(database):
    day = date(2025, 5, 1)
    do(database, day)
    for number in range(3):
        database.add(HabitCheck(day=day + timedelta(days=number), habit="Read"))
    database.add(Application(company="Company", applied_on=day))
    database.commit()
    assert {"habits", "jobs"} <= story(database, MAY).keys()
    change_preferences(disabled_modules={"habits", "jobs"})
    assert not {"habits", "jobs"} & story(database, MAY).keys()


def test_never_shows_what_you_wrote(client, database):
    day = date(2025, 5, 1)
    do(database, day, times=3)
    database.add(JournalPage(day=day, text="Private " * 60))
    database.add(Task(title="Secret task", done_on=day))
    database.commit()
    page = client.get("/look-back/2025/5").text
    assert '"count": 60' in page
    assert not [word for word in ("Private", "Secret") if word in page]


def test_all_time_starts_on_your_first_day(client, database):
    began = date.today() - timedelta(days=800)
    do(database, began)
    do(database, date.today(), times=2)
    screens = story(database, Period(began=look_back.first_day(database)))
    assert (screens["days"]["count"], screens["days"]["of"]) == (2, 801)
    assert len(screens["wall"]["levels"]) == 801
    bars = {bar["label"]: bar["value"] for bar in screens["done"]["bars"]}
    assert (bars[str(began.year)], sum(bars.values())) == (1, 3)
    assert "All time" in client.get("/look-back").text


def test_a_year_counts_from_the_day_you_began(database):
    do(database, date(2025, 12, 30))
    screens = story(database, YEAR)
    assert screens["wall"]["levels"] == [1, 0]
    assert [bar["label"] for bar in screens["done"]["bars"]] == ["December"]


def test_dates_of_all_time_have_their_year(database):
    do(database, date(2025, 5, 20), times=4)
    do(database, date(2025, 6, 20))
    screens = story(database, Period(began=date(2025, 5, 20)))
    assert screens["day"]["date"] == "20 May 2025"
    assert screens["month"]["name"] == "May 2025"


def test_jobs_show_how_far_they_got(database):
    day = date(2025, 5, 1)
    do(database, day)
    for number, stage in enumerate(["Applied", "Interview"], 1):
        database.add(Application(id=number, company="Company", stage=stage, applied_on=day))
        database.add(StageChange(application_id=number, stage=stage, day=day + timedelta(days=4)))
    database.commit()
    jobs = story(database, MAY)["jobs"]
    assert (jobs["count"], jobs["replies"], jobs["interviews"], jobs["offers"]) == (2, 1, 1, 0)


def test_insights_has_a_cover_for_month_year_and_all_time(client, database):
    today = date.today()
    do_on_days(database, date(2020, 1, 1), 6)
    do(database, today)
    page = client.get("/insights").text
    links = [f"/look-back/{today.year}/{today.month}", f"/look-back/{today.year}", "/look-back/"]
    places = [page.index(f'href="{link}"') for link in links]
    assert places == sorted(places)


def test_a_month_is_whole_but_other_days_have_no_shade(database):
    do(database, date(2025, 5, 30))
    assert story(database, MAY)["wall"]["levels"] == [None] * 29 + [1, 0]


def test_the_future_has_no_page(client, database):
    year = date.today().year + 1
    do(database, date(year, 1, 1))
    assert client.get(f"/look-back/{year}").status_code == 404
    assert "look-back" not in client.get(f"/calendar/{year}").text


def test_is_offered_after_seven_days_with_something_done(client, database):
    today = date.today()
    link = f"/look-back/{today.year}/{today.month}"
    assert "7 to go" in client.get("/insights").text
    do_on_days(database, date(2020, 1, 1), 5)
    do(database, today, times=3)
    assert "1 to go" in client.get("/insights").text
    assert "/look-back/" not in client.get("/").text + client.get("/insights").text
    do(database, date(2020, 1, 6))
    assert link in client.get("/").text
    assert link in client.get("/insights").text
    assert f'href="/look-back/{today.year}"' in client.get(f"/calendar/{today.year}").text


def test_averages_bridge_a_gap_but_stop_after_the_last_value():
    values = {date(2025, 5, 1): 2, date(2025, 5, 3): 4}
    averages = look_back.averages_of(values, MAY.days, reach=1)
    assert averages[:3] == [2, 3, 4]
    assert averages[3:] == [None] * 28


def test_a_year_has_a_point_for_each_week():
    weeks = look_back.steps(YEAR.days)
    assert weeks[0][0] == date(2025, 1, 1)
    assert sum(len(week) for week in weeks) == 365
    assert weeks[1][0] - weeks[0][0] == timedelta(days=7)


def test_too_little_is_not_called_strong_or_busiest(database):
    today = date.today()
    do(database, today, times=2)
    database.add(HabitCheck(day=today, habit="Read"))
    database.commit()
    assert list(story(database, Period(today.year))) == ["opening", "done", "wall"]


def test_a_finished_month_is_offered_for_a_week(database):
    do_on_days(database, date(2025, 5, 20), 6)
    do(database, date(2025, 6, 1))
    june = Period(2025, 6)
    assert look_back.under_calendar(database, june, today=date(2025, 6, 7)) == MAY
    assert look_back.under_calendar(database, june, today=date(2025, 6, 8)) == june
    assert look_back.under_calendar(database, MAY, today=date(2025, 6, 7)) == MAY


def test_last_year_has_no_cover_when_it_only_has_last_month(database, monkeypatch):
    class NewYear(date):
        @classmethod
        def today(cls):
            return cls(2026, 1, 9)

    monkeypatch.setattr(look_back, "date", NewYear)
    do_on_days(database, date(2025, 12, 20), 6)
    do(database, date(2026, 1, 2))
    titles = [period.title for period in look_back.covers(database)]
    assert titles == ["January", "2026", "All time", "December"]
    do(database, date(2025, 11, 28))
    assert look_back.covers(database)[-1].title == "2025"
