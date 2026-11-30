import json
import sqlite3
import threading

from app import audit, config
from app.db import write_tx

from conftest import act, report


def _append(n):
    for i in range(n):
        with write_tx() as conn:
            audit.append(conn, "u-ramesh", "INCIDENT_REPORTED", f"e{i}", {"n": i, "text": "ଓଡ଼ିଆ"})


def test_genesis_and_links(client):
    _append(3)
    entries = sorted(client.get("/api/audit").json(), key=lambda e: e["index"])
    assert [e["index"] for e in entries] == [0, 1, 2]
    assert entries[0]["prev_hash"] == "0" * 64
    assert entries[1]["prev_hash"] == entries[0]["entry_hash"]
    assert entries[2]["prev_hash"] == entries[1]["entry_hash"]


def test_hash_is_sha256_of_canonical_json(client):
    _append(1)
    e = client.get("/api/audit").json()[0]
    import hashlib

    body = {k: e[k] for k in ("index", "prev_hash", "actor", "action", "entity_id", "payload",
                              "client_time", "server_time")}
    expected = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                                         ensure_ascii=False).encode()).hexdigest()
    assert e["entry_hash"] == expected


def test_verify_valid_then_tamper_detected(client):
    _append(5)
    assert client.get("/api/audit/verify").json() == {"valid": True, "checked": 5, "first_broken_index": None}

    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.execute("UPDATE audit_log SET payload = ? WHERE idx = 2", ('{"n":999,"text":"x"}',))
    conn.commit()
    conn.close()

    v = client.get("/api/audit/verify").json()
    assert v == {"valid": False, "checked": 2, "first_broken_index": 2}


def test_deleting_a_row_is_detected(client):
    _append(4)
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.execute("DELETE FROM audit_log WHERE idx = 1")
    conn.commit()
    conn.close()
    assert client.get("/api/audit/verify").json()["first_broken_index"] == 2


def test_concurrent_writes_never_fork(client):
    threads = [threading.Thread(target=_append, args=(20,)) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    v = client.get("/api/audit/verify").json()
    assert v["valid"] is True and v["checked"] == 100


def test_demo_tamper_endpoint_and_reset(client):
    inc = report(client)
    act(client, inc["id"], "assign", "u-control", assignee="u-sector-officer")
    act(client, inc["id"], "acknowledge", "u-sector-officer")
    assert client.get("/api/audit/verify").json()["valid"] is True

    t = client.post("/api/demo/tamper").json()
    v = client.get("/api/audit/verify").json()
    assert v["valid"] is False and v["first_broken_index"] == t["tampered_index"]

    client.post("/api/demo/reset")
    assert client.get("/api/audit/verify").json() == {"valid": True, "checked": 0, "first_broken_index": None}
    assert client.get("/api/incidents").json() == []


def test_demo_endpoints_hidden_when_demo_mode_off(client, monkeypatch):
    monkeypatch.setattr(config, "DEMO_MODE", False)
    assert client.post("/api/demo/tamper").status_code == 404
    assert client.post("/api/demo/reset").status_code == 404
