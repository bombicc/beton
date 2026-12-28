def test_a_new_user_is_welcomed_once(new_client):
    assert new_client.get("/").url.path == "/welcome"
    assert new_client.post("/welcome").url.path == "/"
    assert new_client.get("/").url.path == "/"


def test_choices_are_kept(new_client):
    new_client.post("/settings/modules/jobs")
    new_client.post("/settings/habits", data={"entry": "Swim"})
    page = new_client.post("/welcome").text
    assert "/jobs" not in page
    assert "Swim" in page


def test_an_existing_user_goes_straight_to_today(client):
    assert client.get("/").url.path == "/"
