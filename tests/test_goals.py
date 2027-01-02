from datetime import date, timedelta

from conftest import use_modules
from sqlmodel import Session

from beton.database import open_database
from beton.goals import times_reached
from beton.preferences import data_dir
from beton.tables import Goal, GoalTick, JournalPage, PlanItem

TODAY = date.today()


def test_goals_fill_in_from_what_you_record(client):
    client.post("/goals", data={"measure": "plan", "period": "week", "target": 2})
    client.post(f"/day/{TODAY}/plan", data={"text": "Study"})
    assert "0 of 2" in client.get("/goals").text
    client.post("/plan/1/done")
    assert "1 of 2" in client.get("/goals").text


def test_a_finished_task_counts_like_on_its_day(client):
    client.post("/goals", data={"measure": "plan", "period": "week", "target": 2})
    client.post("/tasks", data={"title": "Pay the rent", "due": TODAY})
    client.post("/tasks/1/done")
    assert "1 of 1 done" in client.get("/").text
    assert "1 of 2" in client.get("/goals").text
    client.post("/tasks", data={"title": "Call mum"})
    client.post(f"/day/{TODAY}/plan/task/2")
    client.post("/plan/1/done")  # in the plan and a task, but only once
    assert "2 of 2" in client.get("/goals").text
    use_modules(client, without="tasks")
    assert "1 of 2" in client.get("/goals").text


def test_own_goals_are_ticked_by_hand(client):
    goal = {"measure": "own", "period": "month", "title": "Finish portfolio"}
    client.post("/goals", data=goal)
    assert 'aria-pressed="true"' in client.post("/goals/1/done").text
    assert 'aria-pressed="false"' in client.post("/goals/1/done").text
    assert "Finish portfolio" not in client.delete("/goals/1").text


def test_goals_without_a_name_or_measure_are_rejected(client):
    for goal in ({"measure": "own", "title": " "}, {"measure": "other"}):
        data = goal | {"period": "week"}
        assert client.post("/goals", data=data).status_code == 422


def test_goals_of_a_hidden_module_are_hidden(client):
    client.post("/goals", data={"measure": "applications", "period": "week"})
    use_modules(client, without="jobs")
    assert "Applications sent" not in client.get("/goals").text


def test_goals_can_be_changed_and_reached_once(client):
    client.post("/goals", data={"measure": "plan", "period": "once", "target": 5})
    assert "0 of 6" in client.put("/goals/1", data={"target": 6}).text


def test_the_heading_counts_the_goals_you_reached(client):
    assert "No goals yet" in client.get("/goals").text
    page = client.post("/goals", data={"measure": "own", "period": "once", "title": "Move"}).text
    assert "<b>0</b> of 1 goal reached" in page
    assert "<b>1</b> of 1 goal reached" in client.post("/goals/1/done").text


def reached(first, last):
    with Session(open_database(data_dir())) as database:
        return times_reached(database, first, last)


def save(*rows):
    with Session(open_database(data_dir())) as database:
        database.add_all(rows)
        database.commit()


def test_a_weekly_goal_counts_each_week_you_reach_it(client):
    monday = date(2026, 3, 2)
    save(Goal(measure="plan", period="week", target=2, since=monday))
    for week, items in enumerate([2, 1, 3]):
        day = monday + timedelta(weeks=week)
        save(*[PlanItem(title="Gym", day=day + timedelta(days=n), done=True) for n in range(items)])
    assert reached(date(2026, 3, 1), date(2026, 3, 31)) == 2
    assert reached(monday, monday) == 0  # it was full on Tuesday
    assert reached(date(2026, 4, 1), date(2026, 4, 30)) == 0


def test_a_new_goal_does_not_count_what_was_before(client):
    today = date.today()
    save(*[JournalPage(day=today - timedelta(days=n), text="Hello") for n in range(400)])
    client.post("/goals", data={"measure": "journal", "period": "year", "target": 1})
    assert reached(date.min, today - timedelta(days=1)) == 0
    assert reached(today, today) == 1  # full from the start


def test_ticking_a_goal_again_keeps_what_you_reached_before(client):
    last_year = date.today().replace(day=1, month=1) - timedelta(days=1)
    save(Goal(measure="own", period="year", title="Swim"), GoalTick(goal_id=1, day=last_year))
    assert 'aria-pressed="false"' in client.get("/goals").text
    for pressed in ("true", "false"):
        assert f'aria-pressed="{pressed}"' in client.post("/goals/1/done").text
        assert reached(last_year, last_year) == 1
    client.delete("/goals/1")
    assert reached(last_year, last_year) == 0


def test_the_same_goal_is_only_added_once(client):
    for _ in range(2):
        answer = client.post("/goals", data={"measure": "plan", "period": "week", "target": 5})
    assert answer.status_code == 204
    assert "already have" in answer.headers["hx-trigger"]
    client.post("/goals", data={"measure": "plan", "period": "month", "target": 5})
    assert client.get("/goals").text.count("of 5</strong>") == 2


def test_how_often_a_goal_counts_can_change(client):
    client.post("/goals", data={"measure": "plan", "period": "week", "target": 5})
    page = client.put("/goals/1", data={"target": 5, "period": "month"}).text
    assert "this month" in page
    assert "this month" in client.put("/goals/1", data={"target": 5, "period": "once"}).text


def test_only_spaces_are_not_a_day_written_about(client):
    client.post("/goals", data={"measure": "journal", "period": "week", "target": 3})
    client.put(f"/day/{TODAY}/journal", data={"text": " \n "})
    assert "0 of 3" in client.get("/goals").text


def test_nothing_to_count_is_chosen_at_first(client):
    page = client.get("/goals").text
    assert page.index('<option value="">Choose what') < page.index('value="own"')
    assert client.post("/goals", data={"measure": "", "period": "week"}).status_code == 422
