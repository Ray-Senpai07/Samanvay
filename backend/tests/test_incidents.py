from datetime import datetime, timedelta, timezone

from conftest import act, report, uid


def actions(client):
    return [e["action"] for e in sorted(client.get("/api/audit").json(), key=lambda e: e["index"])]


def test_full_lifecycle(client):
    inc = report(client)
    assert inc["status"] == "REPORTED"

    r = act(client, inc["id"], "assign", "u-control", assignee="u-sector-officer")
    assert r.status_code == 200
    assert r.json()["incident"]["status"] == "ASSIGNED"
    assert r.json()["incident"]["escalation_due_at"] is not None

    r = act(client, inc["id"], "acknowledge", "u-sector-officer")
    assert r.json()["incident"]["status"] == "ACKNOWLEDGED"
    r = act(client, inc["id"], "resolve", "u-sector-officer")
    assert r.json()["incident"]["status"] == "RESOLVED"

    assert actions(client) == ["INCIDENT_REPORTED", "ASSIGNED", "NOTIFICATION_SENT", "ACKNOWLEDGED", "RESOLVED"]
    assert client.get("/api/audit/verify").json()["valid"] is True


def test_duplicate_report_is_ignored(client):
    body = {"id": uid(), "type": "FIRE", "sector_id": "s-gundicha", "severity": "HIGH",
            "reported_by": "u-ramesh", "client_time": datetime.now(timezone.utc).isoformat()}
    first = client.post("/api/incidents", json=body).json()
    second = client.post("/api/incidents", json=body).json()
    assert first["duplicate"] is False and second["duplicate"] is True
    assert len(client.get("/api/incidents").json()) == 1
    assert actions(client) == ["INCIDENT_REPORTED"]


def test_duplicate_action_is_ignored(client):
    inc = report(client)
    act(client, inc["id"], "assign", "u-control", assignee="u-sector-officer")
    op = {"op_id": uid(), "actor": "u-sector-officer"}
    client.post(f"/api/incidents/{inc['id']}/acknowledge", json=op)
    r = client.post(f"/api/incidents/{inc['id']}/acknowledge", json=op)
    assert r.json()["duplicate"] is True
    assert actions(client).count("ACKNOWLEDGED") == 1


def test_volunteer_cannot_acknowledge(client):
    inc = report(client)
    assert act(client, inc["id"], "acknowledge", "u-ramesh").status_code == 403


def test_status_never_moves_backwards(client):
    inc = report(client)
    act(client, inc["id"], "resolve", "u-sector-officer")
    r = act(client, inc["id"], "acknowledge", "u-sp")  # late ack arriving after resolve
    assert r.status_code == 200
    assert r.json()["incident"]["status"] == "RESOLVED"
    last = client.get("/api/audit").json()[0]
    assert last["action"] == "ACKNOWLEDGED" and last["payload"]["status_unchanged"] is True


def test_delayed_sync_is_flagged(client):
    old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    report(client, client_time=old)
    entry = client.get("/api/audit").json()[0]
    assert entry["delayed_sync"] is True
    assert entry["client_time"] == old and entry["server_time"] != old


def test_unknown_sector_rejected(client):
    r = client.post("/api/incidents", json={"id": uid(), "type": "FIRE", "sector_id": "nope",
                                            "reported_by": "u-ramesh"})
    assert r.status_code == 400
