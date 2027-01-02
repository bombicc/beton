import json
from datetime import date, timedelta

from beton.habits import habit_week, weeks_before
from beton.preferences import load_preferences

TODAY = date.today()


def check(client, *days_ago):
    for ago in days_ago:
        client.post(f"/day/{TODAY - timedelta(days=ago)}/habit", data={"habit": "Read"})


def rate(client, rating, score, status=204):
    answer = client.put(f"/day/{TODAY}/rating", data={"rating": rating, "score": score})
    assert answer.status_code == status


def sleep(client, hours, status=204):
    assert client.put(f"/day/{TODAY}/sleep", data={"hours": hours}).status_code == status


def test_streaks_count_days_in_a_row(client):
    check(client, 0, 1, 2, 4)
    assert "3 days in a row" in client.get("/habits").text


def test_a_streak_survives_until_today_is_over(client):
    check(client, 1, 2)
    assert "2 days in a row" in client.get("/habits").text


def test_a_missed_day_ends_the_streak(client):
    check(client, 2, 3)
    assert "in a row" not in client.get("/habits").text


def test_this_week_is_next_to_what_is_usual():
    monday = TODAY - timedelta(days=TODAY.weekday())
    before = {monday - timedelta(days=ago) for ago in (1, 2, 3, 8)}  # three days, then one
    row = habit_week("Read", before | {TODAY})
    assert (row.so_far, row.usually) == ("1", "2")
    assert len(row.cells) == TODAY.weekday() + 1
    assert habit_week("Read", {TODAY}).usually == ""


def test_weeks_before_a_habit_began_stay_empty():
    monday = TODAY - timedelta(days=TODAY.weekday())
    weeks = weeks_before({monday - timedelta(days=8), monday - timedelta(days=9)}, 3)
    assert [week.done for week in weeks] == [None, 2, 0]


def test_ratings_are_saved_and_shown(client):
    rate(client, "Mood", 4)
    sleep(client, "7.5")
    assert 'value="4" checked' in client.get("/").text
    page = client.get("/habits").text
    assert "4 of 5" in page
    assert "7.5 hours" in page


def test_ratings_can_be_cleared(client):
    sleep(client, "7")
    sleep(client, "")
    rate(client, "Mood", 4)
    rate(client, "Mood", "")
    page = client.get("/habits").text
    assert "7 hours" not in page
    assert "4 of 5" not in page
    assert "checked" not in client.get("/").text.split('class="ratings"')[1]


def test_impossible_ratings_are_rejected(client):
    for score in (6, 0, "good"):
        rate(client, "Mood", score, status=422)
    sleep(client, 25, status=422)


def test_your_own_ratings_are_like_any_other(client):
    for name in ("Stress", "Calm & <quiet>"):
        client.post("/lists/ratings", data={"entry": name})
        rate(client, name, 2)
    for page in ("/", "/habits", "/insights"):
        text = client.get(page).text
        assert "Stress" in text
        assert "Calm &amp; &lt;quiet&gt;" in text
    client.delete("/lists/ratings", params={"entry": "Stress"})
    assert "Stress" not in client.get("/habits").text


def rename(client, name, old, new):
    return client.put(f"/lists/{name}", data={"old": old, "new": new})


def test_a_renamed_rating_keeps_its_days(client):
    rate(client, "Mood", 4)
    page = rename(client, "ratings", "Mood", "Feeling").text
    assert "4 of 5" in page
    assert "Mood" not in page


def test_a_renamed_habit_keeps_its_days_and_its_place(client):
    check(client, 0, 1, 2)
    assert "3 days in a row" in rename(client, "habits", "Read", "Books").text
    assert load_preferences().habits == ["Books", "Exercise"]


def test_two_habits_cannot_get_the_same_name(client):
    check(client, 0)
    for answer in (
        rename(client, "habits", "Exercise", " Read "),
        client.post("/lists/habits", data={"entry": "Read"}),
    ):
        assert "You already have" in answer.headers["HX-Trigger"]
    assert load_preferences().habits == ["Read", "Exercise"]
    assert "<b>1</b> habit ticked off" in client.get("/habits").text


def test_a_name_used_before_gets_the_days_of_both(client):
    check(client, 0, 1)
    client.post(f"/day/{TODAY - timedelta(days=2)}/habit", data={"habit": "Jog"})
    question = rename(client, "habits", "Read", "jog")
    assert "“Jog” has days from before" in json.loads(question.headers["HX-Trigger"])["ask"]
    assert load_preferences().habits == ["Read", "Exercise"]

    answer = {"old": "Read", "new": "jog", "join": "true"}
    assert "3 days in a row" in client.put("/lists/habits", data=answer).text
    assert load_preferences().habits == ["Jog", "Exercise"]


def test_a_removed_habit_comes_back_with_its_days(client):
    check(client, 0, 1)
    page = client.delete("/lists/habits", params={"entry": "Read"}).text
    assert "2 days in a row" not in page
    assert "2 days in a row" in client.post("/lists/habits", data={"entry": "read"}).text
    assert load_preferences().habits == ["Exercise", "Read"]


def test_the_order_is_yours(client):
    client.post("/lists/habits", data={"entry": "Swim"})
    client.post("/lists/habits/up", data={"entry": "Swim"})
    assert load_preferences().habits == ["Read", "Swim", "Exercise"]
    for odd in ("Read", "Gone"):  # the first one, and one that another tab removed
        client.post("/lists/habits/up", data={"entry": odd})
    assert load_preferences().habits == ["Read", "Swim", "Exercise"]


def test_what_is_enough_sleep(client):
    assert 'value="9"' in client.put("/habits/sleep", data={"hours": 9}).text
    assert client.put("/habits/sleep", data={"hours": 0}).status_code == 422


def test_sleep_that_is_removed_keeps_its_hours(client):
    sleep(client, 8)
    assert "8 hours" not in client.delete("/habits/sleep").text
    assert 'name="hours"' not in client.get("/").text
    assert "8 hours" in client.post("/habits/sleep").text


def test_a_habit_colours_its_day(client):
    page = client.post(f"/day/{TODAY}/habit", data={"habit": "Read"}).text
    assert 'class="square today shade' in page
    assert 'class="square today shade' in client.get("/").text
    page = client.post(f"/day/{TODAY}/habit", data={"habit": "Read"}).text
    assert 'class="square today"' in page


def test_capitals_do_not_make_another_habit(client):
    answer = client.post("/lists/habits", data={"entry": "read"})
    assert "Read" in answer.headers["hx-trigger"]
    client.request("PUT", "/lists/habits", data={"old": "Read", "new": "READ"})
    assert load_preferences().habits[0] == "READ"


def test_halves_are_rounded_up():
    monday = TODAY - timedelta(days=TODAY.weekday())
    before = {monday - timedelta(days=ago) for ago in (1, 2, 8, 9, 10)}  # two days, then three
    assert habit_week("Read", before).usually == "3"


def test_half_an_hour_can_be_enough(client):
    client.request("PUT", "/habits/sleep", data={"hours": 7.5})
    assert 'value="7.5"' in client.get("/habits").text
    sleep(client, 7.3333)
    assert ">7.3</a>" in client.get("/habits").text


def test_the_weeks_before_appear_once_there_is_one(client):
    check(client, 0)
    assert "The weeks before" not in client.get("/habits").text
    check(client, 7)
    assert "The weeks before" in client.get("/habits").text


def test_a_square_ticks_its_habit(client):
    square = f'id="habit-1-{TODAY}" class="level-{{}} {{}}"'
    assert square.format(0, "") in client.get("/habits").text
    page = client.post(f"/habits/days/{TODAY}", data={"habit": "Read"}).text
    assert square.format(4, "ticked") in page
    assert "<b>1</b> habit ticked off this week" in page
    assert 'aria-pressed="true"' in client.get("/").text.split(f'id="habit-{TODAY}-Read"')[1][:40]
    assert square.format(0, "") in client.post(f"/habits/days/{TODAY}", data={"habit": "Read"}).text


def test_a_rating_still_opens_its_day(client):
    page = client.get("/habits").text.split("How you felt")[1]
    assert f'href="/day/{TODAY}"' in page
