from datetime import date, timedelta

TODAY = date.today()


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
    assert "1 of 1 done" in client.get("/").text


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


def test_due_tasks_are_counted_on_the_day(client):
    client.post("/tasks", data={"title": "Send CV", "due": str(TODAY)})
    assert "Add from tasks, 1 due" in client.get("/").text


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
