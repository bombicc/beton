import socket
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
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


def test_a_second_start_only_opens_the_first(started, capsys, monkeypatch):
    started.other.listen()
    monkeypatch.setattr(start, "is_beton", lambda: True)
    start.main()
    started.open.assert_called_once_with(f"http://{start.HOST}:{start.PORT}")
    started.run.assert_not_called()
    assert "already running" in capsys.readouterr().out


def test_another_program_is_not_taken_for_beton(started, capsys):
    with ThreadingHTTPServer((start.HOST, 0), SimpleHTTPRequestHandler) as server:
        start.PORT = server.server_port
        Thread(target=server.serve_forever).start()
        start.main()
        server.shutdown()
    started.open.assert_not_called()
    started.run.assert_not_called()
    assert "Another program already uses" in capsys.readouterr().out
