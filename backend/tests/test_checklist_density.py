from app.seed import CHECKLIST_TEMPLATE

from conftest import now, uid


def checklist_body(failed=()):
    return {
        "id": uid(), "sector_id": "s-saradhabali", "submitted_by": "u-ramesh", "client_time": now(),
        "items": [{"item_id": i["id"], "passed": i["id"] not in failed, "note": "blocked" if i["id"] in failed else ""}
                  for i in CHECKLIST_TEMPLATE["items"]],
    }


def test_checklist_all_pass(client):
    r = client.post("/api/checklists", json=checklist_body()).json()
    assert r["checklist"]["passed_count"] == 10 and r["checklist"]["failed_count"] == 0
    assert client.get("/api/incidents").json() == []


def test_failed_critical_item_creates_incident_once(client):
    body = checklist_body(failed=("exit_clear", "lighting"))  # exit_clear critical, lighting not
    client.post("/api/checklists", json=body)
    again = client.post("/api/checklists", json=body).json()
    assert again["duplicate"] is True
    incs = client.get("/api/incidents").json()
    assert len(incs) == 1
    assert incs[0]["type"] == "CHECKLIST_FAILURE" and "Emergency exit" in incs[0]["description"]


def test_pdf_report(client):
    body = checklist_body(failed=("barricades",))
    client.post("/api/checklists", json=body)
    r = client.get(f"/api/checklists/{body['id']}/report.pdf")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF" and len(r.content) > 2000


def test_density_critical_creates_one_alert_and_assigns(client):
    for v in (1.5, 3.0, 4.5):
        assert client.post("/api/sectors/s-saradhabali/density", json={"density": v}).json()["alert_incident"] is None
    r = client.post("/api/sectors/s-saradhabali/density", json={"density": 5.5}).json()
    assert r["level"] == "critical"
    alert = r["alert_incident"]
    assert alert["type"] == "DENSITY_ALERT" and alert["status"] == "ASSIGNED"
    assert alert["assigned_to"] == "u-sector-officer"

    # bouncing around critical must not spam new incidents while one is open
    client.post("/api/sectors/s-saradhabali/density", json={"density": 4.0})
    client.post("/api/sectors/s-saradhabali/density", json={"density": 6.0})
    assert len(client.get("/api/incidents").json()) == 1
    actions = [e["action"] for e in client.get("/api/audit").json()]
    assert actions.count("DENSITY_ALERT") == 1


def test_sector_colors_follow_thresholds(client):
    client.post("/api/sectors/s-gundicha/density", json={"density": 4.2})
    s = next(x for x in client.get("/api/sectors").json() if x["id"] == "s-gundicha")
    assert s["level"] == "warning"


def test_state_endpoint(client):
    st = client.get("/api/state").json()
    assert {"incidents", "sectors", "notifications", "checklists", "scenario", "server_time"} <= set(st)


def test_voice_disabled_without_credentials(client):
    r = client.post("/api/voice/asr", json={"audio_base64": "AAAA"})
    assert r.status_code == 503
