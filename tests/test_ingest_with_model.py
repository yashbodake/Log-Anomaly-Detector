import os
import pytest
import shutil
from fastapi.testclient import TestClient
from app.model import scorer
from app.model.store import alert_store
from app.config import settings

@pytest.fixture(autouse=True)
def clean_system_state():
    """Ensure clean scorer singleton, alert_store, and model file for each test."""
    original_artifact = scorer.model_artifact
    scorer.model_artifact = None
    alert_store.clear()

    # Back up existing model file if any, and delete it so tests start fresh
    model_backup = None
    if os.path.exists(settings.MODEL_PATH):
        model_backup = settings.MODEL_PATH + ".bak"
        shutil.copy2(settings.MODEL_PATH, model_backup)
        os.remove(settings.MODEL_PATH)

    yield

    # Clean up files and restore backups
    if os.path.exists(settings.MODEL_PATH):
        os.remove(settings.MODEL_PATH)
    if model_backup and os.path.exists(model_backup):
        shutil.move(model_backup, settings.MODEL_PATH)

    # Restore in-memory singleton
    scorer.model_artifact = original_artifact
    alert_store.clear()

def test_model_lifecycle_and_scoring_flow(client: TestClient):
    # 1. Check status before training
    resp = client.get("/model/status")
    assert resp.status_code == 200
    assert resp.json() == {"trained": False}

    # 2. Ingest line before training returns 503 Service Unavailable
    line_payload = {
        "raw_line": '192.168.1.10 - - [08/Jun/2026:09:00:01 +0000] "GET /api/health HTTP/1.1" 200 128',
        "format": "nginx"
    }
    resp = client.post("/ingest/line", json=line_payload)
    assert resp.status_code == 503
    assert resp.json()["error"] == "MODEL_NOT_TRAINED"

    # 3. Train with too few samples (< 50) returns 422
    train_payload_too_few = {
        "entries": [line_payload] * 10,
        "n_estimators": 50,
        "contamination": 0.05
    }
    resp = client.post("/model/train", json=train_payload_too_few)
    assert resp.status_code == 422
    assert resp.json()["error"] == "INSUFFICIENT_SAMPLES"

    # 4. Load baseline data from fixtures
    fixture_path = "tests/fixtures/normal.log"
    assert os.path.exists(fixture_path), "Missing tests/fixtures/normal.log"
    with open(fixture_path, "r") as f:
        lines = [line.strip() for line in f if line.strip()]

    # Make sure we have enough lines (at least 50)
    assert len(lines) >= 50, f"Fixture normal.log has {len(lines)} lines; need at least 50"

    # 5. Train with baseline data
    entries = [{"raw_line": line, "format": "nginx"} for line in lines]
    train_payload = {
        "entries": entries,
        "n_estimators": 50,
        "contamination": 0.05
    }
    resp = client.post("/model/train", json=train_payload)
    assert resp.status_code == 200
    train_data = resp.json()
    assert train_data["status"] == "trained"
    assert train_data["n_samples"] >= 50
    assert train_data["n_estimators"] == 50
    assert train_data["contamination"] == 0.05
    assert "trained_at" in train_data
    assert "feature_means" in train_data

    # 6. Check status after training
    resp = client.get("/model/status")
    assert resp.status_code == 200
    status_data = resp.json()
    assert status_data["trained"] is True
    assert status_data["n_samples"] == train_data["n_samples"]
    assert status_data["n_estimators"] == 50
    assert status_data["contamination"] == 0.05
    assert status_data["model_path"] == settings.MODEL_PATH

    # 7. Ingest single line after training succeeds and returns scores
    resp = client.post("/ingest/line", json=line_payload)
    assert resp.status_code == 200
    scored_data = resp.json()
    assert scored_data["anomaly_score"] is not None
    assert 0.0 <= scored_data["anomaly_score"] <= 1.0
    assert scored_data["is_anomaly"] is not None
    assert isinstance(scored_data["is_anomaly"], bool)
    assert len(scored_data["top_features"]) <= 3

    # 8. Ingest batch after training
    batch_payload = {
        "entries": [
            line_payload,
            # Extremely anomalous log line (huge payload, 500 error, 3 AM hour, deep path)
            {
                "raw_line": '10.0.0.99 - - [08/Jun/2026:03:00:00 +0000] "POST /api/v1/admin/super/export/secrets HTTP/1.1" 500 9999999',
                "format": "nginx"
            }
        ]
    }
    resp = client.post("/ingest/batch", json=batch_payload)
    assert resp.status_code == 200
    batch_data = resp.json()
    assert batch_data["total"] == 2
    assert "anomaly_count" in batch_data
    assert len(batch_data["results"]) == 2
    
    # Check that the anomaly was captured in the store
    # The anomaly count in the batch response must match those flagged is_anomaly=True
    expected_anoms = sum(1 for r in batch_data["results"] if r["is_anomaly"])
    assert batch_data["anomaly_count"] == expected_anoms
    
    # Confirm alert_store has captured them
    assert len(alert_store) == expected_anoms

    # 9. Ingest file after training
    alert_store.clear()
    file_content = (
        '192.168.1.10 - - [08/Jun/2026:09:00:01 +0000] "GET /api/health HTTP/1.1" 200 128\n'
        '10.0.0.99 - - [08/Jun/2026:03:00:00 +0000] "POST /api/v1/admin/super/export/secrets HTTP/1.1" 500 9999999\n'
    )
    files = {"file": ("test.log", file_content.encode("utf-8"), "text/plain")}
    resp = client.post("/ingest/file", files=files)
    assert resp.status_code == 200
    file_data = resp.json()
    assert file_data["filename"] == "test.log"
    assert file_data["total_lines"] == 2
    assert file_data["parsed_lines"] == 2
    assert file_data["skipped_lines"] == 0
    assert file_data["anomaly_count"] == len(file_data["anomalies"])
    assert len(alert_store) == file_data["anomaly_count"]

    # 10. Verify model reloading from disk
    # Clear in-memory singleton
    scorer.model_artifact = None
    assert scorer.is_trained() is False

    # Force load from disk
    success = scorer.load_model_from_disk(settings.MODEL_PATH)
    assert success is True
    assert scorer.is_trained() is True
    assert scorer.model_artifact["n_samples"] == train_data["n_samples"]
