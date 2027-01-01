"""The copies of earlier days, and what happens when the journal can't be used."""

import logging
from datetime import date, timedelta

import pytest

from beton.backups import get_copies
from beton.database import open_database
from beton.preferences import data_dir

YESTERDAY = str(date.today() - timedelta(days=1))


def write(client, text):
    return client.put(f"/day/{YESTERDAY}/journal", data={"text": text})


def journal(client):
    return client.get(f"/day/{YESTERDAY}").text


@pytest.fixture
def copied(client):
    """Somebody who wrote something yesterday, and something else today."""
    write(client, "Old words")
    open_database(data_dir()).dispose()
    backups = data_dir() / "backups"
    backups.mkdir(exist_ok=True)
    (backups / f"{YESTERDAY}.db").write_bytes((data_dir() / "beton.db").read_bytes())
    write(client, "New words")
    return client


def test_going_back_and_returning(copied):
    page = copied.get("/settings").text
    assert "Go back to an earlier day" in page
    answer = copied.post("/go-back", data={"name": YESTERDAY})
    assert answer.headers["HX-Redirect"] == "/"
    assert "Old words" in journal(copied)

    [before] = [name for name in get_copies(data_dir()) if " " in name]
    copied.post("/go-back", data={"name": before})
    assert "New words" in journal(copied)


@pytest.mark.parametrize("name", ["2001-01-01", "../beton", "", "unfinished"])
def test_only_copies_can_come_back(copied, name):
    assert copied.post("/go-back", data={"name": name}).status_code in (404, 422)
    assert "New words" in journal(copied)


def test_what_a_crash_left_behind_is_not_used_on_the_copy(copied):
    left = data_dir() / "beton.db-journal"
    left.write_bytes(b"half a change")
    copied.post("/go-back", data={"name": YESTERDAY})
    assert "Old words" in journal(copied)
    assert not left.exists() or left.read_bytes() != b"half a change"


@pytest.mark.parametrize("keep", [0.5, 0.1])
def test_a_damaged_journal_shows_the_way_back(copied, keep):
    open_database(data_dir()).dispose()
    open_database.cache_clear()
    file = data_dir() / "beton.db"
    content = file.read_bytes()
    file.write_bytes(b"garbage!" * 100 + content[800 : int(len(content) * keep)])
    (data_dir() / "backups" / f"{date.today()}.db").unlink(missing_ok=True)

    page = copied.get("/")
    assert page.status_code == 500
    assert "Your journal can't be opened" in page.text
    assert YESTERDAY in page.text
    assert str(date.today()) not in get_copies(data_dir())  # a damaged copy helps nobody

    copied.post("/go-back", data={"name": YESTERDAY})
    assert "Old words" in journal(copied)


def test_a_full_disk_is_told_without_your_words_in_the_terminal(copied, caplog):
    with open_database(data_dir()).connect() as connection:
        connection.exec_driver_sql("PRAGMA query_only = ON")
    try:
        with caplog.at_level(logging.INFO):
            answer = write(copied, "My secret")
    finally:
        open_database(data_dir()).dispose()
    assert answer.status_code == 507
    assert "Keep this page open" in answer.text
    assert "My secret" not in caplog.text


def test_you_can_look_at_many_days_and_still_return(copied):
    backups = data_dir() / "backups"
    for second in range(10, 20):
        (backups / f"{date.today()} 00-00-{second}.db").write_bytes(b"from an earlier return")
    (backups / "2001-01-01 10-00-00.db").write_bytes(b"from long ago")
    copied.post("/go-back", data={"name": YESTERDAY})
    returns = [name for name in get_copies(data_dir()) if " " in name]
    assert len(returns) == 11
    assert "2001-01-01 10-00-00" not in returns
