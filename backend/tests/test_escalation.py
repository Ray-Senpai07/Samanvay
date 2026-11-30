from datetime import datetime, timedelta, timezone

from app import config
from app.escalation import check_escalations

from conftest import act, report


def get(client, incident_id):
    return next(i for i in client.get("/api/incidents").json() if i["id"] == incident_id)


def test_escalates_up_the_chain_and_stops_at_top(client, monkeypatch):
    monkeypatch.setattr(config, "ESCALATION_SECONDS", 2)
    inc = report(client)
    act(client, inc["id"], "assign", "u-control", assignee="u-sector-officer")

    t0 = datetime.now(timezone.utc)
    assert check_escalations(t0) == []  # not yet due
    assert check_escalations(t0 + timedelta(seconds=3)) == [inc["id"]]
    i = get(client, inc["id"])
    assert i["escalation_level"] == 1 and i["assigned_to"] == "u-sp"
    assert i["next_level_name"] == "Collector Puri"

    assert check_escalations(t0 + timedelta(seconds=6)) == [inc["id"]]
    i = get(client, inc["id"])
    assert i["escalation_level"] == 2 and i["assigned_to"] == "u-collector"
    assert i["escalation_due_at"] is None  # top of the chain

    assert check_escalations(t0 + timedelta(seconds=60)) == []
    audit = client.get("/api/audit").json()
    assert sum(e["action"] == "ESCALATED" for e in audit) == 2
    notes = client.get("/api/notifications").json()
    assert {n["to_user"] for n in notes} == {"u-sector-officer", "u-sp", "u-collector"}
    assert client.get("/api/audit/verify").json()["valid"] is True


def test_acknowledge_stops_escalation(client, monkeypatch):
    monkeypatch.setattr(config, "ESCALATION_SECONDS", 2)
    inc = report(client)
    act(client, inc["id"], "assign", "u-control", assignee="u-sector-officer")
    act(client, inc["id"], "acknowledge", "u-sector-officer")
    assert check_escalations(datetime.now(timezone.utc) + timedelta(seconds=30)) == []
    assert get(client, inc["id"])["escalation_level"] == 0


def test_late_ack_does_not_roll_back_escalation(client, monkeypatch):
    monkeypatch.setattr(config, "ESCALATION_SECONDS", 2)
    inc = report(client)
    act(client, inc["id"], "assign", "u-control", assignee="u-sector-officer")
    check_escalations(datetime.now(timezone.utc) + timedelta(seconds=3))
    act(client, inc["id"], "acknowledge", "u-sector-officer")  # original assignee, synced late
    i = get(client, inc["id"])
    assert i["status"] == "ACKNOWLEDGED" and i["escalation_level"] == 1


def test_real_background_loop(client, monkeypatch):
    """Short real-time check: the asyncio loop itself escalates."""
    import asyncio

    from app.escalation import escalation_loop

    monkeypatch.setattr(config, "ESCALATION_SECONDS", 1)
    inc = report(client)
    act(client, inc["id"], "assign", "u-control", assignee="u-sector-officer")

    async def run():
        task = asyncio.create_task(escalation_loop())
        await asyncio.sleep(2.5)
        task.cancel()

    asyncio.run(run())
    assert get(client, inc["id"])["escalation_level"] >= 1
