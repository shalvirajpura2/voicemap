"""smoke: app imports, health works without keys, frontend is served."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert set(r.json()["langs"]) == {"en", "hi", "gu"}


def test_frontend_served():
    assert client.get("/").status_code == 200


def test_unbuilt_endpoint_is_501_not_500():
    r = client.post("/api/geocode", json={"query": "ISKCON"})
    assert r.status_code in (200, 501)


def test_rate_limit_per_person_then_recovers(monkeypatch):
    from app import main, routing

    async def geocode(*a, **k):
        return []
    monkeypatch.setattr(routing, "geocode", geocode)
    monkeypatch.setitem(main.LIMITS, "/api/geocode", (2, 100))
    main._hits.clear()
    hit = lambda ip: client.post("/api/geocode", json={"query": "x"}, headers={"X-Forwarded-For": ip}).status_code
    assert [hit("1.1.1.1"), hit("1.1.1.1"), hit("1.1.1.1")] == [200, 200, 429]
    assert hit("2.2.2.2") == 200  # someone else isn't punished
    assert client.get("/api/health").status_code == 200  # free endpoints never limited
