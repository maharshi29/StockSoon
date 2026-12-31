import importlib

from fastapi.testclient import TestClient


def test_write_protection(monkeypatch):
    module = importlib.import_module("stocksoon.api.app")
    monkeypatch.setattr(module, "KEY", "test-secret")
    with TestClient(module.app) as c:
        assert c.post("/api/v1/training", json={"dataset_id": "unknown"}).status_code == 403
        r = c.post(
            "/api/v1/training",
            json={"dataset_id": "unknown"},
            headers={"X-Admin-Key": "test-secret"},
        )
        assert r.status_code == 404 and r.headers.get("X-Request-ID")
        assert c.get("/health", headers={"Content-Length": "999999999"}).status_code == 413
