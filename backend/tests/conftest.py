"""Each test gets a fresh throwaway SQLite file and no background escalation loop."""
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "ESCALATION_LOOP_ENABLED", False)
    monkeypatch.setattr(config, "DEMO_MODE", True)
    from app.main import app

    with TestClient(app) as c:  # "with" runs startup (init_db + seed)
        yield c


def uid() -> str:
    return str(uuid.uuid4())


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def report(client, **overrides) -> dict:
    body = {
        "id": uid(), "type": "MEDICAL", "sector_id": "s-saradhabali", "description": "test",
        "severity": "HIGH", "reported_by": "u-ramesh", "client_time": now(),
    }
    body.update(overrides)
    r = client.post("/api/incidents", json=body)
    assert r.status_code == 200, r.text
    return r.json()["incident"]


def act(client, incident_id, action, actor, **extra):
    body = {"op_id": uid(), "actor": actor, "client_time": now(), **extra}
    return client.post(f"/api/incidents/{incident_id}/{action}", json=body)
