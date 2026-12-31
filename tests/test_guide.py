from datetime import date, timedelta

from conftest import use_modules

from beton.preferences import change_preferences

TODAY = date.today()


def test_the_guide_is_in_the_menu(client):
    assert 'href="/guide"' in client.get("/tasks").text
    assert "Plan my day" in client.get("/guide").text


def test_the_guide_leaves_out_what_is_switched_off(client):
    use_modules(client, without="goals")
    assert "Set a goal" not in client.get("/guide").text


def test_insights_leads_to_enough_sleep(client):
    for ago in range(1, 25):
        day = TODAY - timedelta(days=ago)
        client.put(f"/day/{day}/sleep", data={"hours": 8 if ago % 2 else 5})
        client.put(f"/day/{day}/rating", data={"rating": "Mood", "score": 5 if ago % 2 else 2})
        client.put(f"/day/{day}/rating", data={"rating": "Energy", "score": 5 if ago % 2 else 2})
    page = client.get("/insights").text
    assert page.count("7 hours of sleep or more") == 2
    assert page.count('href="/habits#enough-sleep"') == 1
    assert 'id="enough-sleep"' in client.get("/habits").text


def test_the_evening_review_can_be_switched_off(client):
    assert "Evening review" in client.get("/").text
    client.post("/settings/choices", data={"review": "false"})
    assert "Evening review" not in client.get("/").text
    change_preferences(review=True)
    assert "Evening review" in client.get("/").text
