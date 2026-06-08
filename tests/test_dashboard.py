import pytest
from fastapi.testclient import TestClient
from app.model.store import alert_store
from app.ingest.schemas import ScoredResultSchema

@pytest.fixture(autouse=True)
def clean_store():
    """Ensure alert_store is cleared before and after each test."""
    alert_store.clear()
    yield
    alert_store.clear()

def test_dashboard_renders_with_no_anomalies(client: TestClient):
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "No Anomalies Found" in resp.text
    assert "LOGANO" in resp.text.upper()

def test_dashboard_renders_with_alerts_and_filters(client: TestClient):
    # Add dummy alerts to the store
    alert1 = ScoredResultSchema(
        raw_line='127.0.0.1 - - [08/Jun/2026:09:00:00 +0000] "GET /api/v1/users HTTP/1.1" 200 100',
        timestamp="2026-06-08T09:00:00Z",
        remote_addr="127.0.0.1",
        status_code=200,
        bytes_sent=100,
        anomaly_score=0.35,
        is_anomaly=False,
        top_features=["hour_of_day"],
        features={"status_code": 200.0, "bytes_sent": 100.0},
    )
    alert2 = ScoredResultSchema(
        raw_line='10.0.0.9 - - [08/Jun/2026:03:00:00 +0000] "POST /api/v1/admin HTTP/1.1" 500 9999',
        timestamp="2026-06-08T03:00:00Z",
        remote_addr="10.0.0.9",
        status_code=500,
        bytes_sent=9999,
        anomaly_score=0.85,
        is_anomaly=True,
        top_features=["status_code", "bytes_sent"],
        features={"status_code": 500.0, "bytes_sent": 9999.0},
    )

    alert_store.append(alert1)
    alert_store.append(alert2)

    # 1. Query dashboard with low min_score (should show both)
    resp = client.get("/dashboard?min_score=0.3")
    assert resp.status_code == 200
    assert "127.0.0.1" in resp.text
    assert "10.0.0.9" in resp.text
    assert "No Anomalies Found" not in resp.text

    # 2. Query dashboard with high min_score (should show only alert2)
    resp = client.get("/dashboard?min_score=0.6")
    assert resp.status_code == 200
    assert "127.0.0.1" not in resp.text
    assert "10.0.0.9" in resp.text

    # 3. Query dashboard with limit=1 (should show only 1 item, sorted by score desc -> alert2)
    resp = client.get("/dashboard?min_score=0.3&limit=1")
    assert resp.status_code == 200
    assert "127.0.0.1" not in resp.text
    assert "10.0.0.9" in resp.text

def test_dashboard_clear_endpoint(client: TestClient):
    # Add dummy alerts to the store
    alert = ScoredResultSchema(
        raw_line='127.0.0.1 - - [08/Jun/2026:09:00:00 +0000] "GET /api/v1/users HTTP/1.1" 200 100',
        timestamp="2026-06-08T09:00:00Z",
        remote_addr="127.0.0.1",
        status_code=200,
        bytes_sent=100,
        anomaly_score=0.75,
        is_anomaly=True,
        top_features=["hour_of_day"],
        features={"status_code": 200.0, "bytes_sent": 100.0},
    )
    alert_store.append(alert)
    assert len(alert_store) == 1

    # Call clear endpoint - should clear and redirect
    resp = client.post("/dashboard/clear", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/dashboard"
    assert len(alert_store) == 0
