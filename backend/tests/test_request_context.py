from fastapi.testclient import TestClient

from app.main import app


def test_request_id_is_generated_when_missing() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    rid = resp.headers.get("X-Request-ID")
    assert isinstance(rid, str)
    assert len(rid) >= 8


def test_request_id_is_preserved_when_provided() -> None:
    client = TestClient(app)
    resp = client.get("/health", headers={"X-Request-ID": "abc-123"})
    assert resp.status_code == 200
    assert resp.headers.get("X-Request-ID") == "abc-123"
