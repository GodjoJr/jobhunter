from fastapi.testclient import TestClient

from jobhunter.api import main


def test_health_ok(monkeypatch):
    monkeypatch.setattr(main, "db_ok", lambda: True)
    r = TestClient(main.app).get("/api/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": True}


def test_health_db_down(monkeypatch):
    monkeypatch.setattr(main, "db_ok", lambda: False)
    r = TestClient(main.app).get("/api/health")
    assert r.status_code == 503 and r.json()["database"] is False
