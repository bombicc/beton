from datetime import date, timedelta

TODAY = date.today()


def check(client, *days_ago):
    for ago in days_ago:
        client.post(f"/day/{TODAY - timedelta(days=ago)}/habit", data={"habit": "Read"})


def test_streaks_count_days_in_a_row(client):
    check(client, 0, 1, 2, 4)
    assert "3 days in a row" in client.get("/habits").text


def test_a_streak_survives_until_today_is_over(client):
    check(client, 1, 2)
    assert "2 days in a row" in client.get("/habits").text


def test_a_missed_day_ends_the_streak(client):
    check(client, 2, 3)
    assert "in a row" not in client.get("/habits").text


def test_ratings_are_saved_and_shown(client):
    saved = client.put(f"/day/{TODAY}/ratings", data={"mood": 4, "sleep": "7.5"})
    assert saved.status_code == 204
    assert 'value="4" checked' in client.get("/").text
    page = client.get("/habits").text
    assert "4 of 5" in page
    assert "7.5 hours" in page


def test_ratings_can_be_cleared(client):
    client.put(f"/day/{TODAY}/ratings", data={"sleep": "7"})
    client.put(f"/day/{TODAY}/ratings", data={"sleep": ""})
    assert "7 hours" not in client.get("/habits").text


def test_impossible_ratings_are_rejected(client):
    for ratings in ({"mood": 6}, {"energy": 0}, {"sleep": 25}):
        assert client.put(f"/day/{TODAY}/ratings", data=ratings).status_code == 422


def test_a_renamed_habit_keeps_its_days(client):
    client.put("/settings/habits", data={"entry": ["Raed", "Swim"]})
    for ago in range(3):
        client.post(f"/day/{TODAY - timedelta(days=ago)}/habit", data={"habit": "Raed"})
    client.put("/settings/habits", data={"entry": ["Read", "Swim"]})
    assert "3 days in a row" in client.get("/habits").text
    client.put("/settings/habits", data={"entry": ["Swim", "Read"]})  # another order is no rename
    assert "3 days in a row" in client.get("/habits").text


def test_a_name_used_before_gets_the_days_of_both(client):
    for habit, ago in [("Run", 0), ("Run", 1), ("Jog", 1), ("Jog", 2)]:
        client.post(f"/day/{TODAY - timedelta(days=ago)}/habit", data={"habit": habit})
    client.put("/settings/habits", data={"entry": ["Run"]})
    client.put("/settings/habits", data={"entry": ["Jog"]})
    assert "3 days in a row" in client.get("/habits").text


def test_replacing_the_whole_list_moves_no_days(client):
    client.put("/settings/habits", data={"entry": ["Read", "Swim"]})
    client.post(f"/day/{TODAY}/habit", data={"habit": "Read"})
    client.put("/settings/habits", data={"entry": ["Draw", "Walk"]})
    client.put("/settings/habits", data={"entry": ["Read"]})
    assert "1 day" in client.get("/habits").text
