from fastapi.testclient import TestClient

def test_health_check_endpoint(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "model_trained" in data
    assert "alert_count" in data
    assert "uptime_seconds" in data
