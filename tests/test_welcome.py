from conftest import use_modules

from beton.modules import MODULES
from beton.preferences import FIRST_ORDER


def tick(client, *pages):
    return client.post("/settings/modules", data={"order": FIRST_ORDER, "enabled": pages})


def test_a_new_user_is_welcomed_once(new_client):
    assert new_client.get("/").url.path == "/welcome"
    assert new_client.post("/welcome").url.path == "/"
    assert new_client.get("/").url.path == "/"


def test_a_new_user_starts_with_only_what_they_ticked(new_client):
    menu = tick(new_client, "habits", "notes").text
    assert 'href="/habits"' in menu
    assert 'href="/tasks"' not in menu
    page = new_client.post("/welcome").text
    assert 'href="/notes"' in page
    assert 'href="/tasks"' not in page


def test_the_colour_comes_first_and_stays(new_client):
    page = new_client.get("/welcome").text
    assert page.index('name="colour"') < page.index('name="enabled"')
    new_client.post("/settings/choices", data={"colour": "moss"})
    tick(new_client, "goals")
    page = new_client.post("/welcome").text
    assert 'data-colour="moss"' in page
    assert 'href="/goals"' in page
    assert 'href="/tasks"' not in page


def test_without_a_tick_there_is_only_today(new_client):
    page = new_client.post("/welcome").text
    assert 'id="add"' in page
    assert not any(f'href="/{module.id}"' in page for module in MODULES)


def test_every_page_can_be_ticked_and_shows_how_it_works(new_client):
    page = new_client.get("/welcome").text
    script = new_client.get("/static/welcome.js").text
    assert set(FIRST_ORDER) == {module.id for module in MODULES}
    for module in MODULES:
        assert f'name="enabled" value="{module.id}"' in page
        assert f"  async {module.id}() {{" in script


def test_choices_are_kept(new_client):
    use_modules(new_client, without="jobs")
    new_client.post("/lists/habits", data={"entry": "Swim"})
    page = new_client.post("/welcome").text
    assert "/jobs" not in page
    assert "Swim" in page


def test_the_menu_stays_on_the_welcome_page(new_client):
    menu = use_modules(new_client, without="jobs", headers={"hx-current-url": "/welcome"}).text
    assert "aria-current" not in menu


def test_an_existing_user_goes_straight_to_today(client):
    assert client.get("/").url.path == "/"
