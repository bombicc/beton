from conftest import use_modules


def test_a_new_user_is_welcomed_once(new_client):
    assert new_client.get("/").url.path == "/welcome"
    assert new_client.post("/welcome").url.path == "/"
    assert new_client.get("/").url.path == "/"


def test_choices_are_kept(new_client):
    use_modules(new_client, without="jobs")
    new_client.post("/settings/habits", data={"entry": "Swim"})
    page = new_client.post("/welcome").text
    assert "/jobs" not in page
    assert "Swim" in page


def test_the_menu_stays_on_the_welcome_page(new_client):
    menu = use_modules(new_client, without="jobs", headers={"hx-current-url": "/welcome"}).text
    assert "aria-current" not in menu


def test_an_existing_user_goes_straight_to_today(client):
    assert client.get("/").url.path == "/"
