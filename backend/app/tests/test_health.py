from fastapi.testclient import TestClient

from app.main import app


def test_health():
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "farmerconnect-ai-backend"


def test_root():
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert "FarmerConnect AI" in res.json()["name"]
