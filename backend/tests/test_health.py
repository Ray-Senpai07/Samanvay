def test_health_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["seed"] == {"users": 5, "sectors": 5}


def test_seed_is_idempotent(client):
    from app.seed import seed

    seed()
    seed()
    assert len(client.get("/api/users").json()) == 5
    assert len(client.get("/api/sectors").json()) == 5


def test_sectors_marked_placeholder(client):
    for s in client.get("/api/sectors").json():
        assert s["is_placeholder"] == 1


def test_unknown_api_path_is_404(client):
    assert client.get("/api/does-not-exist").status_code == 404


def test_config_has_frontend_essentials(client):
    cfg = client.get("/api/config").json()
    assert cfg["escalation_chain"] == ["u-sector-officer", "u-sp", "u-collector"]
    assert len(cfg["checklist_template"]["items"]) == 10
    assert cfg["density_thresholds"]["critical"] == 5.0
    assert cfg["bhashini_enabled"] is False
