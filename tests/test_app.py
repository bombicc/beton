from datetime import date, time, timedelta

import pytest
from conftest import use_modules

from beton.backups import back_up
from beton.calendar import Square
from beton.preferences import settings_file
from beton.reading import read_plan

TODAY = date.today()


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/day/2026-02-28",
        "/calendar/2026/12",
        "/calendar/2028",
        "/settings",
        "/guide",
        "/jobs",
    ],
)
def test_pages_open(client, path):
    assert client.get(path).status_code == 200


@pytest.mark.parametrize("path", ["/nothing", "/day/2026-02-30", "/calendar/2026/13"])
def test_wrong_addresses_fail_politely(client, path):
    assert client.get(path).status_code in (404, 422)


def test_plan_is_saved_ticked_and_removed(client):
    plan = client.post(f"/day/{TODAY}/plan", data={"text": "18:00 Buy bread"}).text
    assert "Buy bread" in plan
    assert ">0 of 1 done</span>" in plan
    assert ">1 of 1 done</span>" in client.post("/plan/1/done").text
    assert "Buy bread" in client.get("/").text
    assert "Buy bread" not in client.delete("/plan/1").text
    assert client.post("/plan/1/done").status_code == 404


def test_plan_text_cannot_inject_html(client):
    plan = client.post(f"/day/{TODAY}/plan", data={"text": "<script>alert(1)</script>"}).text
    assert "<script>" not in plan


def test_journal_is_saved_per_day(client):
    yesterday = TODAY - timedelta(days=1)
    client.put(f"/day/{TODAY}/journal", data={"text": "First\n\nțară, naïve, 日記"})
    client.put(f"/day/{TODAY}/journal", data={"text": "Rewritten țară"})
    assert "Rewritten țară" in client.get(f"/day/{TODAY}").text
    assert "Rewritten" not in client.get(f"/day/{yesterday}").text

    client.put(f"/day/{TODAY}/journal", data={"text": ""})
    assert "Rewritten" not in client.get(f"/day/{TODAY}").text


def test_habits_can_be_changed_and_ticked(client):
    client.post("/lists/habits", data={"entry": "  Swim "})
    client.post("/lists/habits", data={"entry": " "})
    page = client.get("/").text
    assert page.count('name="habit"') == 3
    assert 'aria-pressed="true"' in client.post(f"/day/{TODAY}/habit", data={"habit": "Swim"}).text
    assert 'aria-pressed="false"' in client.post(f"/day/{TODAY}/habit", data={"habit": "Swim"}).text


def test_module_can_be_switched_off_and_on(client):
    assert "/habits" not in use_modules(client, without="habits").text
    assert client.get("/habits").status_code == 404
    assert 'name="habit"' not in client.get("/").text

    menu = use_modules(client).text
    assert "/habits" in menu
    assert client.get("/habits").status_code == 200


def test_appearance_is_saved_without_touching_modules(client):
    use_modules(client, without="jobs")
    choice = {"theme": "dark", "colour": "rust"}
    assert client.post("/settings/choices", data=choice).status_code == 204

    page = client.get("/settings").text
    assert 'data-theme="dark" data-colour="rust"' in page
    assert client.get("/jobs").status_code == 404


def test_switching_the_theme_keeps_the_colour(client):
    client.post("/settings/choices", data={"theme": "light", "colour": "moss"})
    client.post("/settings/choices", data={"theme": "dark"})
    assert 'data-theme="dark" data-colour="moss"' in client.get("/").text


def test_the_start_screen_can_be_switched_off(client):
    assert 'data-start="true"' in client.get("/").text
    client.post("/settings/choices", data={"start": ["false", "true"]})
    assert 'data-start="true"' in client.get("/").text
    client.post("/settings/choices", data={"start": "false"})
    assert 'data-start="false"' in client.get("/").text


def test_the_time_until_sleep_can_be_changed(client):
    assert 'data-idle="5"' in client.get("/").text
    client.post("/settings/choices", data={"idle": "15"})
    assert 'data-idle="15"' in client.get("/").text
    assert client.post("/settings/choices", data={"idle": "-1"}).status_code == 422


def test_invalid_appearance_is_rejected(client):
    assert client.post("/settings/choices", data={"theme": "pink"}).status_code == 422


@pytest.mark.parametrize("headers", [{"origin": "https://evil.example"}, {"host": "evil.example"}])
def test_other_websites_cannot_change_anything(client, headers):
    response = use_modules(client, without="jobs", headers=headers)
    assert response.status_code in (400, 403)
    assert client.get("/jobs").status_code == 200


@pytest.mark.parametrize(
    ("text", "start", "end", "title"),
    [
        ("Gym", None, None, "Gym"),
        (" 9.30 Run ", time(9, 30), None, "Run"),
        ("18:00-19:30 Gym", time(18), time(19, 30), "Gym"),
        ("25:00 Gym", None, None, "25:00 Gym"),
        ("2 applications", None, None, "2 applications"),
    ],
)
def test_reading_plans(text, start, end, title):
    item = read_plan(text, TODAY)
    assert (item.start, item.end, item.title) == (start, end, title)


def test_empty_plans_are_ignored():
    assert read_plan("   ", TODAY) is None


def test_squares():
    yesterday, tomorrow = TODAY - timedelta(days=1), TODAY + timedelta(days=1)
    assert Square(yesterday, planned=9, done=3).style == "shade"
    assert Square(yesterday, planned=9, done=8).style == "shade deep"
    assert Square(yesterday, planned=9, done=9).style == "shade deep whole"
    assert Square(TODAY).style == "today"
    assert Square(tomorrow, planned=2).label == "2 planned"
    assert (Square(date(2026, 12, 27)).row, Square(date(2026, 12, 27)).column) == (3, 6)


def test_today_gets_its_colour_with_the_first_thing_done():
    assert Square(TODAY, planned=3).style == "today"
    assert Square(TODAY, planned=3, done=1).style == "today shade"


def test_backups_are_made_once_a_day_and_old_ones_removed(tmp_path):
    (tmp_path / "beton.db").touch()
    (tmp_path / "backups").mkdir()
    for number in range(20):
        (tmp_path / "backups" / f"2020-01-{number + 1:02}.db").touch()
    back_up(tmp_path)
    copies = sorted(copy.stem for copy in (tmp_path / "backups").iterdir())
    assert len(copies) == 14
    assert copies[-1] == str(TODAY)


@pytest.mark.parametrize(
    ("page", "first"), [("/", "plan"), ("/tasks", "task"), ("/notes", "note"), ("/jobs", "plan")]
)
def test_quick_add_starts_with_what_belongs_to_the_page(client, page, first):
    form = client.get(page).text.split('id="quick-form"')[1]
    assert form.split('class="button" value="')[1].startswith(first)


def test_a_page_has_only_one_add_button(client):
    for page, has_button in [("/", True), ("/search", True), ("/tasks", False), ("/notes", False)]:
        assert ('id="add-anything"' in client.get(page).text) == has_button


def test_quick_add_leaves_out_modules_that_are_off(client):
    assert 'value="task"' in client.get("/insights").text
    use_modules(client, without="tasks")
    assert 'value="task"' not in client.get("/insights").text


@pytest.mark.parametrize("text", ["", "[]", '{"colour": "pink", "theme": "dark"}'])
def test_damaged_settings_do_not_lock_you_out(client, text):
    settings_file().write_text(text)
    assert client.get("/").status_code == 200


def test_a_typing_mistake_in_the_settings_file_loses_nothing(client):
    settings_file().write_text('{"habits": ["Swim"],}')
    client.post("/settings/choices", data={"theme": "dark"})
    assert "Swim" in settings_file().with_suffix(".broken.json").read_text()


def test_a_mistake_in_the_settings_file_is_told(client):
    told = "There is a mistake in settings.json"
    assert told not in client.get("/").text
    settings_file().write_text('{"habits": ["Swim"],}')
    assert told in client.get("/").text
    client.post("/settings/choices", data={"theme": "dark"})
    assert told not in client.get("/").text


def test_a_day_is_backed_up_while_beton_keeps_running(client, tmp_path):
    client.get("/")
    client.get("/")
    [copy] = (tmp_path / "backups").iterdir()
    copy.unlink()
    client.get("/")
    assert copy.exists()


def test_odd_input_does_not_break(client):
    for address in ("/day/9999-12-31", "/day/2026-02-30", "/calendar/2026/13", "/notes/one"):
        answer = client.get(address)
        assert (answer.status_code, "Not here" in answer.text) == (404, True)
    assert client.post("/search", data={"words": "\u0301"}).status_code == 200  # only an accent


@pytest.mark.parametrize("content", ['["Swim"]', '{"theme": 5}'])
def test_settings_that_make_no_sense_are_told_and_kept(client, content):
    settings_file().write_text(content)
    assert "There is a mistake in settings.json" in client.get("/").text
    client.post("/settings/defaults")
    assert settings_file().with_suffix(".broken.json").read_text() == content
    assert "There is a mistake in settings.json" not in client.get("/").text
