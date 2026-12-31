from datetime import date, timedelta

TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)


def test_answers_appear_on_the_day(client):
    answer = {"question": "What went well?", "text": "Finished the chapter"}
    assert client.put(f"/review/{TODAY}/answers", data=answer).status_code == 204
    assert "Finished the chapter" in client.get(f"/review/{TODAY}").text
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


def test_own_questions(client):
    client.post("/lists/questions", data={"entry": "Who did you help?"})
    assert "Who did you help?" in client.get(f"/review/{TODAY}").text


def test_a_corrected_question_takes_only_this_days_answer_along(client):
    old, new = "What went well?", "What went really well?"
    for day in (TODAY, YESTERDAY):
        client.put(f"/review/{day}/answers", data={"question": old, "text": "The chapter"})
    client.put("/lists/questions", data={"old": old, "new": new, "day": str(TODAY)})
    assert "The chapter" in client.get(f"/review/{TODAY}").text
    assert old not in client.get("/").text
    assert old in client.get(f"/day/{YESTERDAY}").text


def test_the_review_plans_tomorrow(client):
    assert f"/day/{TODAY + timedelta(days=1)}/plan" in client.get(f"/review/{TODAY}").text
    assert f"/day/{TODAY}/plan" in client.get(f"/review/{YESTERDAY}").text
    assert "/plan" not in client.get(f"/review/{TODAY - timedelta(days=9)}").text


def test_the_review_can_be_switched_off(client):
    assert f"/review/{TODAY}" in client.get("/").text
    client.post("/settings/choices", data={"review": "false"})
    assert "/review/" not in client.get("/").text


def test_the_button_goes_once_you_answered(client):
    assert 'class="button closing"' in client.get("/").text
    client.put(f"/review/{TODAY}/answers", data={"question": "What was hard?", "text": "Rain"})
    page = client.get("/").text
    assert 'class="button closing"' not in page
    assert f"/review/{TODAY}" in page


def test_an_answer_to_a_removed_question_can_still_be_changed(client):
    question = "What went well?"
    client.put(f"/review/{TODAY}/answers", data={"question": question, "text": "The bread"})
    client.request("DELETE", "/lists/questions", params={"entry": question})
    page = client.get(f"/review/{TODAY}").text
    assert "The bread" in page
    assert f"Edit {question}" not in page
    assert question not in client.get(f"/review/{YESTERDAY}").text


def test_only_spaces_are_not_an_answer(client):
    client.put(f"/review/{TODAY}/answers", data={"question": "What was hard?", "text": " \n"})
    assert "What was hard?" not in client.get("/").text
