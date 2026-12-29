import socket
from unittest.mock import Mock

import pytest

from beton import __main__ as start


@pytest.fixture
def started(monkeypatch):
    """Notes what would be opened and started, on a port that is only used here."""
    with socket.socket() as other:
        other.bind((start.HOST, 0))
        monkeypatch.setattr(start, "PORT", other.getsockname()[1])
        started = Mock()
        monkeypatch.setattr(start.webbrowser, "open", started.open)
        monkeypatch.setattr(start, "Timer", started.timer)
        monkeypatch.setattr(start.uvicorn, "run", started.run)
        started.other = other
        yield started


def test_starts_beton(started, capsys):
    started.other.close()
    start.main()
    started.run.assert_called_once()
    assert "is running at" in capsys.readouterr().out


def test_a_second_start_only_opens_the_first(started, capsys):
    started.other.listen()
    start.main()
    started.open.assert_called_once_with(f"http://{start.HOST}:{start.PORT}")
    started.run.assert_not_called()
    assert "already running" in capsys.readouterr().out
