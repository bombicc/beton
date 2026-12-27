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


def test_removing_a_task(client):
    client.post("/tasks", data={"title": "Send CV"})
    assert "Send CV" not in client.delete("/tasks/1").text
    assert client.post("/tasks/1/done").status_code == 404
