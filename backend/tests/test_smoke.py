"""Phase 0 smoke: app imports, health works without keys, frontend is served, unbuilt endpoints return 501."""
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
