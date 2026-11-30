"""Point every test at a throwaway SQLite file."""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "test.db")
    from app.main import app

    with TestClient(app) as c:  # "with" runs startup (init_db + seed)
        yield c
