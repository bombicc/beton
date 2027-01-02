from datetime import date, timedelta

from sqlmodel import Session

from beton.database import open_database
from beton.preferences import data_dir
from beton.tables import Task

TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)


def test_tasks_are_grouped_by_urgency(client):
    for title, days in (("Late", -1), ("Now", 0), ("Later", 5)):
        client.post("/tasks", data={"title": title, "due": str(TODAY + timedelta(days=days))})
    page = client.post("/tasks", data={"title": "Someday", "due": ""}).text
    order = ["Overdue", "Late", "Today", "Now", "Coming up", "Later", "No date", "Someday"]
    assert [page.index(f">{word}<") for word in order] == sorted(
        page.index(f">{word}<") for word in order
    )


def test_blank_tasks_are_ignored(client):
    assert "Nothing to do" in client.post("/tasks", data={"title": "  "}).text


def test_ticking_the_plan_finishes_the_task(client):
    client.post("/tasks", data={"title": "Send CV"})
    assert "Planned today" in client.post("/tasks/1/today").text
    client.post("/plan/1/done")
    assert "Finished" in client.get("/tasks").text
    client.post("/plan/1/done")
    assert "Finished" not in client.get("/tasks").text


def test_ticking_the_task_finishes_the_plan(client):
    client.post("/tasks", data={"title": "Send CV"})
    assert "Send CV" in client.get("/").text
    client.post(f"/day/{TODAY}/plan/task/1")
    client.post("/tasks/1/done")
    assert ">1 of 1 done</span>" in client.get("/").text


def test_removing_the_plan_keeps_the_task(client):
    client.post("/tasks", data={"title": "Send CV"})
    client.post("/tasks/1/today")
    client.delete("/plan/1")
    assert "Plan today" in client.get("/tasks").text


def test_unfinished_plans_from_past_days_can_be_planned_again(client):
    client.post("/tasks", data={"title": "Send CV"})
    client.post(f"/day/{TODAY - timedelta(days=1)}/plan/task/1")
    assert "Plan today" in client.get("/tasks").text


def test_a_task_planned_again_before_the_day_is_over_only_moves(client):
    client.post("/tasks", data={"title": "Send CV"})
    client.post(f"/day/{TODAY}/plan/task/1")
    assert "Send CV" in client.post(f"/day/{TODAY + timedelta(days=1)}/plan/again/1").text
    assert 'id="item-1"' not in client.get("/").text
    assert client.get("/tasks").text.count("Planned") == 1


def test_a_day_in_the_words_is_when_it_is_due(client):
    tomorrow = TODAY + timedelta(days=1)
    page = client.post("/tasks", data={"title": "Pay the rent tomorrow"}).text
    assert "<span>Pay the rent</span>" in page
    assert f'value="{tomorrow}"' in page
    quick = client.post("/tasks", data={"title": "Pay the gas by tomorrow", "quick": "true"})
    assert "due tomorrow" in quick.headers["HX-Trigger"]
    picked = {"title": "Pay the gas tomorrow", "due": str(TODAY)}  # the day you picked wins
    assert "Pay the gas tomorrow" in client.post("/tasks", data=picked).text


def test_removing_a_task(client):
    client.post("/tasks", data={"title": "Send CV"})
    assert "Send CV" not in client.delete("/tasks/1").text
    assert client.post("/tasks/1/done").status_code == 404


def test_correcting_a_task_also_corrects_the_plan(client):
    client.post("/tasks", data={"title": "Buy bred"})
    client.post("/tasks/1/today")
    page = client.put("/tasks/1", data={"title": "Buy bread", "due": str(TODAY)}).text
    assert "Buy bread" in page
    assert "Buy bread" in client.get("/").text


def test_removing_a_finished_item_keeps_the_task_finished(client):
    client.post("/tasks", data={"title": "Send CV"})
    client.post("/tasks/1/today")
    client.post("/plan/1/done")
    client.delete("/plan/1")
    assert "Finished" in client.get("/tasks").text


def test_removing_a_task_removes_its_coming_plan(client):
    client.post("/tasks", data={"title": "Send CV"})
    client.post("/tasks/1/today")
    client.delete("/tasks/1")
    assert "Send CV" not in client.get("/").text


def test_planning_can_be_undone(client):
    client.post("/tasks", data={"title": "Send CV"})
    client.post("/tasks/1/today")
    assert "Plan today" in client.delete("/tasks/1/plan").text


def test_a_time_in_a_task_is_used_in_the_plan(client):
    client.post("/tasks", data={"title": "18:00 Call mum"})
    client.post("/tasks/1/today")
    assert "<time>18:00</time>" in client.get("/").text


def test_due_tasks_are_in_todays_plan(client):
    tomorrow = TODAY + timedelta(days=1)
    client.post("/tasks", data={"title": "Send CV", "due": str(TODAY)})
    client.post("/tasks", data={"title": "Pay rent", "due": str(TODAY - timedelta(days=1))})
    client.post("/tasks", data={"title": "Buy a gift", "due": str(tomorrow)})
    page = client.get("/").text
    assert "Send CV<small> due today" in page
    assert 'id="own-task-2"' in page
    assert 'id="own-task-3"' not in page
    assert "Add from tasks</summary>" in page
    assert "Add from tasks, 3 due" in client.get(f"/review/{TODAY}").text


def test_a_due_task_is_ticked_off_in_the_plan(client):
    client.post("/tasks", data={"title": "Send CV", "due": str(TODAY)})
    page = client.post(f"/day/{TODAY}/plan/task/1/done").text
    assert 'aria-pressed="true"' in page
    assert ">1 of 1 done</span>" in page
    assert "Finished" in client.get("/tasks").text


def test_a_finished_task_counts_on_its_day_only_once(client):
    client.post("/tasks", data={"title": "Send CV"})
    client.post("/tasks/1/done")
    assert ">1 of 1 done</span>" in client.get("/").text
    client.post("/tasks", data={"title": "Pay rent"})
    client.post("/tasks/2/today")
    client.post("/tasks/2/done")
    assert ">2 of 2 done</span>" in client.get("/").text


def test_finishing_a_task_later_leaves_the_old_day_alone(client):
    yesterday = TODAY - timedelta(days=1)
    client.post("/tasks", data={"title": "Send CV", "due": str(yesterday)})
    client.post(f"/day/{yesterday}/plan/task/1")
    assert "unfinished yesterday" not in client.get("/").text  # it is in today's plan already
    client.post("/tasks/1/done")
    old_day = client.get(f"/day/{yesterday}", headers={"HX-Request": "true"}).text
    assert ">0 of 1 done</span>" in old_day
    assert ">1 of 1 done</span>" in client.get("/").text


def test_the_summary_follows_the_list(client):
    late = {"title": "Late", "due": str(TODAY - timedelta(days=1))}
    assert "<b>1</b> open, 1 overdue</h1>" in client.post("/tasks", data=late).text
    assert "<b>2</b> open, 1 overdue</h1>" in client.post("/tasks", data={"title": "Someday"}).text
    assert "<b>1</b> open</h1>" in client.post("/tasks/1/done").text


def test_renaming_in_the_plan_renames_the_task(client):
    client.post("/tasks", data={"title": "9:00 Dentist"})
    client.post("/tasks/1/today")
    client.put("/plan/1", data={"text": "11:15 Doctor"})
    assert "Doctor" in client.get("/tasks").text
    client.put("/tasks/1", data={"title": "Doctor", "due": "2030-01-01"})
    assert 'value="11:15 Doctor"' in client.get("/").text


def test_a_task_from_another_page_leaves_that_page_alone(client):
    response = client.post("/tasks", data={"title": "Call mum", "quick": "true"})
    assert (response.status_code, response.text) == (204, "")
    assert "Call mum" in client.get("/tasks").text


def test_an_open_task_belongs_to_the_day_it_was_due(client):
    due = TODAY - timedelta(days=3)
    client.post("/tasks", data={"title": "Send CV", "due": str(due)})
    assert ">0 of 1 done</span>" in client.get(f"/day/{due}").text
    client.post(f"/day/{due}/plan/task/1/done")  # you did it then
    assert ">1 of 1 done</span>" in client.get(f"/day/{due}").text
    assert "Send CV" not in client.get("/").text


def label_of(client, day):
    """What the calendar says about a day."""
    page = client.get(f"/day/{day}").text
    return page.split('<p class="date">')[1].split("</p>")[0]


def test_a_task_finished_late_leaves_its_day_as_it_was(client):
    client.post(f"/day/{YESTERDAY}/plan", data={"text": "Swim"})  # done already
    client.post("/tasks", data={"title": "Late invoice", "due": str(YESTERDAY)})
    assert "1 of 2 done" in label_of(client, YESTERDAY)
    client.post(f"/day/{TODAY}/plan/task/1/done")
    assert "1 of 2 done" in label_of(client, YESTERDAY)
    assert "1 of 1 done" in label_of(client, TODAY)
    assert "done today" in client.get(f"/day/{YESTERDAY}").text


def test_planning_a_late_task_again_leaves_its_day_as_it_was(client):
    client.post(f"/day/{YESTERDAY}/plan", data={"text": "Swim"})
    client.post("/tasks", data={"title": "Late invoice", "due": str(YESTERDAY)})
    client.post("/tasks/1/today")
    assert "1 of 2 done" in label_of(client, YESTERDAY)
    client.post("/tasks/1/done")
    assert "1 of 2 done" in label_of(client, YESTERDAY)
    client.post(f"/day/{YESTERDAY}/plan/task/1/done")  # it was done that day after all
    assert "2 of 2 done" in label_of(client, YESTERDAY)
    assert "done" not in label_of(client, TODAY)


def test_a_planned_task_counts_on_the_day_you_did_it(client):
    tomorrow = TODAY + timedelta(days=1)
    client.post("/tasks", data={"title": "Pack"})
    client.post(f"/day/{tomorrow}/plan/task/1")
    client.post("/tasks/1/done")
    assert "1 of 1 done" in label_of(client, TODAY)
    assert "planned" not in label_of(client, tomorrow)


def test_ticking_a_planned_task_on_a_past_day_counts_then(client):
    client.post("/tasks", data={"title": "Pack"})
    client.post("/tasks/1/today")
    client.put("/plan/1", data={"text": "Pack", "day": str(YESTERDAY)})
    client.post("/plan/1/done")
    with Session(open_database(data_dir())) as database:
        assert database.get(Task, 1).done_on == YESTERDAY


def test_a_task_that_is_due_is_in_the_plan_already(client):
    for days, title in ((-1, "Late"), (0, "Now"), (1, "Soon")):
        client.post("/tasks", data={"title": title, "due": TODAY + timedelta(days=days)})
    page = client.get("/tasks").text
    assert page.count("Plan today") == 1
    assert 'hx-post="/tasks/3/today"' in page
