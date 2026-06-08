import os
import pytest
from fastapi.testclient import TestClient
from app.model import scorer
from app.config import settings

@pytest.fixture(autouse=True)
def train_test_model(client: TestClient):
    """Fixture to automatically train a model before each ingest route test."""
    fixture_path = "tests/fixtures/normal.log"
    with open(fixture_path, "r") as f:
        lines = [line.strip() for line in f if line.strip()]
    entries = [{"raw_line": line, "format": "nginx"} for line in lines]
    payload = {
        "entries": entries,
        "n_estimators": 10,
        "contamination": 0.05
    }
    resp = client.post("/model/train", json=payload)
    assert resp.status_code == 200
    yield
    # Clean up model artifact
    scorer.model_artifact = None
    if os.path.exists(settings.MODEL_PATH):
        os.remove(settings.MODEL_PATH)

def test_ingest_line_nginx(client: TestClient):
    payload = {
        "raw_line": '127.0.0.1 - frank [10/Oct/2024:13:55:36 -0700] "GET /api/v1/users HTTP/1.1" 200 2326',
        "format": "nginx"
    }
    resp = client.post("/ingest/line", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["remote_addr"] == "127.0.0.1"
    assert data["status_code"] == 200
    assert data["bytes_sent"] == 2326
    assert "features" in data
    assert data["features"]["status_code"] == 200.0
    assert data["features"]["bytes_sent"] == 2326.0
    # Day 2: score fields should be populated
    assert data["anomaly_score"] is not None
    assert 0.0 <= data["anomaly_score"] <= 1.0
    assert data["is_anomaly"] is not None
    assert isinstance(data["is_anomaly"], bool)

def test_ingest_line_json(client: TestClient):
    payload = {
        "raw_line": '{"timestamp":"2024-10-10T13:55:36Z","remote_addr":"127.0.0.1","method":"GET","path":"/api/v1/users","status":200,"bytes":2326,"request_time":0.045}',
        "format": "json"
    }
    resp = client.post("/ingest/line", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["remote_addr"] == "127.0.0.1"
    assert data["status_code"] == 200
    assert data["bytes_sent"] == 2326
    assert data["features"]["request_time"] == 0.045
    assert data["anomaly_score"] is not None
    assert 0.0 <= data["anomaly_score"] <= 1.0
    assert data["is_anomaly"] is not None

def test_ingest_line_malformed_returns_422(client: TestClient):
    payload = {
        "raw_line": "malformed line contents",
        "format": "nginx"
    }
    resp = client.post("/ingest/line", json=payload)
    assert resp.status_code == 422
    data = resp.json()
    assert data["error"] == "PARSE_FAILED"
    assert "timestamp" in data

def test_ingest_line_invalid_format_parameter_returns_422(client: TestClient):
    payload = {
        "raw_line": "127.0.0.1 - - [10/Oct/2024:13:55:36 -0700] GET / 200 123",
        "format": "invalid-format-here"
    }
    resp = client.post("/ingest/line", json=payload)
    assert resp.status_code == 422
    data = resp.json()
    assert data["error"] == "INVALID_FORMAT"

def test_ingest_batch(client: TestClient):
    payload = {
        "entries": [
            {
                "raw_line": '127.0.0.1 - - [10/Oct/2024:13:55:36 -0700] "GET /api/v1/users HTTP/1.1" 200 2326',
                "format": "nginx"
            },
            {
                "raw_line": '{"timestamp":"2024-10-10T13:55:36Z","remote_addr":"10.0.0.1","method":"POST","path":"/items","status":201,"bytes":123}',
                "format": "json"
            },
            {
                "raw_line": "this is malformed and should be skipped",
                "format": "nginx"
            }
        ]
    }
    resp = client.post("/ingest/batch", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2  # skipped the malformed one
    assert "anomaly_count" in data
    assert len(data["results"]) == 2
    assert data["results"][0]["remote_addr"] == "127.0.0.1"
    assert data["results"][1]["remote_addr"] == "10.0.0.1"
    assert data["results"][0]["anomaly_score"] is not None
    assert data["results"][1]["anomaly_score"] is not None

def test_ingest_batch_too_large(client: TestClient):
    entry = {
        "raw_line": '127.0.0.1 - - [10/Oct/2024:13:55:36 -0700] "GET / HTTP/1.1" 200 123',
        "format": "nginx"
    }
    # MAX_BATCH_SIZE is 1000
    payload = {
        "entries": [entry] * 1001
    }
    resp = client.post("/ingest/batch", json=payload)
    assert resp.status_code == 413
    data = resp.json()
    assert data["error"] == "BATCH_TOO_LARGE"

def test_ingest_file(client: TestClient, tmp_path):
    file_content = (
        '127.0.0.1 - - [10/Oct/2024:13:55:36 -0700] "GET /api/v1/users HTTP/1.1" 200 2326\n'
        '{"timestamp":"2024-10-10T13:55:36Z","remote_addr":"10.0.0.1","method":"POST","path":"/items","status":201,"bytes":123}\n'
        'malformed line here should be skipped\n'
    )
    
    file_path = tmp_path / "test.log"
    file_path.write_text(file_content)
    
    with open(file_path, "rb") as f:
        files = {"file": ("test.log", f, "text/plain")}
        resp = client.post("/ingest/file", files=files)
        
    assert resp.status_code == 200
    data = resp.json()
    assert data["filename"] == "test.log"
    assert data["total_lines"] == 3
    assert data["parsed_lines"] == 2
    assert data["skipped_lines"] == 1
    assert "anomaly_count" in data
    assert isinstance(data["anomalies"], list)

def test_ingest_file_too_large(client: TestClient):
    # Create content larger than 10MB (MAX_FILE_SIZE_MB = 10)
    # 11MB is 11 * 1024 * 1024 bytes
    large_content = b"a" * (11 * 1024 * 1024)
    files = {"file": ("large.log", large_content, "text/plain")}
    resp = client.post("/ingest/file", files=files)
    assert resp.status_code == 413
    data = resp.json()
    assert data["error"] == "FILE_TOO_LARGE"
