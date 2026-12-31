import pytest
from fastapi.testclient import TestClient

from beton.app import app
from beton.modules import MODULES
from beton.preferences import Preferences, save_preferences

ORIGIN = "http://localhost"


@pytest.fixture
def new_client(tmp_path, monkeypatch):
    """Someone who opens Beton for the first time."""
    monkeypatch.setenv("BETON_DATA_DIR", str(tmp_path))
    return TestClient(app, base_url=ORIGIN, headers={"origin": ORIGIN})


@pytest.fixture
def client(new_client):
    save_preferences(Preferences(disabled_modules=set()))
    return new_client


def use_modules(client, without="", **options):
    """Switch every module on, except one."""
    order = [module.id for module in MODULES]
    enabled = [each for each in order if each != without]
    data = {"order": order, "enabled": enabled}
    return client.post("/settings/modules", data=data, **options)
