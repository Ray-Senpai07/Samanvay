def test_health_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["seed"] == {"users": 4, "sectors": 5}


def test_seed_is_idempotent(client):
    from app.seed import seed

    seed()
    seed()
    assert len(client.get("/api/users").json()) == 4
    assert len(client.get("/api/sectors").json()) == 5


def test_sectors_marked_placeholder(client):
    for s in client.get("/api/sectors").json():
        assert s["is_placeholder"] == 1


def test_unknown_api_path_is_404(client):
    assert client.get("/api/does-not-exist").status_code == 404
