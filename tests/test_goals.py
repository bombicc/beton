from datetime import date

from conftest import use_modules

TODAY = date.today()


def test_goals_fill_in_from_what_you_record(client):
    client.post("/goals", data={"measure": "plan", "period": "week", "target": 2})
    client.post(f"/day/{TODAY}/plan", data={"text": "Study"})
    assert "0 of 2" in client.get("/goals").text
    client.post("/plan/1/done")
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
