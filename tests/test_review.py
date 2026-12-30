from datetime import date, timedelta

from conftest import use_modules

from beton.preferences import Preferences

TODAY = date.today()


def test_every_step_opens(client):
    for step in ("plan", "habits", "questions", "tomorrow"):
        assert client.get(f"/review/{TODAY}/{step}").status_code == 200
    assert client.get(f"/review/{TODAY}/other").status_code == 422


def test_answers_appear_on_the_day(client):
    answer = {"question": "What went well?", "text": "Finished the chapter"}
    assert client.put(f"/review/{TODAY}/answers", data=answer).status_code == 204
    assert "Finished the chapter" in client.get(f"/review/{TODAY}/questions").text
    assert "Finished the chapter" in client.get("/").text


def test_answers_keep_the_order_of_the_questions(client):
    for question in (
        "What did you learn?",
        "Removed question",
        "What was hard?",
        "What went well?",
    ):
        client.put(f"/review/{TODAY}/answers", data={"question": question, "text": "Something"})
    page = client.get("/").text
    places = [page.index(q) for q in ("went well?", "was hard?", "you learn?", "Removed question")]
    assert places == sorted(places)


def test_empty_steps_are_left_out(client):
    for question in Preferences().questions:
        client.delete("/lists/questions", params={"entry": question})
    use_modules(client, without="habits")
    page = client.get(f"/review/{TODAY}/plan").text
    assert "Step 1 of 2" in page
    assert f"/review/{TODAY}/tomorrow" in page


def test_own_questions(client):
    client.post("/lists/questions", data={"entry": "Who did you help?"})
    assert "Who did you help?" in client.get(f"/review/{TODAY}/questions").text


def test_adding_while_looking_back_counts_as_done(client):
    assert """hx-vals='{"done": true}'""" in client.get(f"/review/{TODAY}/plan").text
    added = client.post(f"/day/{TODAY}/plan", data={"text": "Cooked dinner", "done": "true"})
    assert "1 of 1 done" in added.text


def test_old_days_have_nothing_left_to_plan(client):
    assert "Step 1 of 3" in client.get(f"/review/{TODAY - timedelta(days=9)}/plan").text
    assert "Step 1 of 4" in client.get(f"/review/{TODAY - timedelta(days=1)}/plan").text
