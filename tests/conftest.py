import pytest
from fastapi.testclient import TestClient

from beton.app import app

ORIGIN = "http://localhost"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("BETON_DATA_DIR", str(tmp_path))
    return TestClient(app, base_url=ORIGIN, headers={"origin": ORIGIN})
