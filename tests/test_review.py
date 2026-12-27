from datetime import date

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


def test_empty_steps_are_left_out(client):
    client.post("/settings/questions", data={"questions": ""})
    client.post("/settings/modules/habits", data={})
    page = client.get(f"/review/{TODAY}/plan").text
    assert "step 1 of 2" in page
    assert f"/review/{TODAY}/tomorrow" in page


def test_own_questions(client):
    client.post("/settings/questions", data={"questions": "Who did you help?\n\n"})
    assert "Who did you help?" in client.get(f"/review/{TODAY}/questions").text
