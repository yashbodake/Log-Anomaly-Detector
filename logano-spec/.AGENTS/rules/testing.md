# Testing Conventions — LogAno

> Loaded by Claude Code when working in `tests/` directory.

## Test Structure
Tests mirror the app structure:
```
tests/
├── conftest.py              ← shared fixtures (FastAPI test client, mock model)
├── fixtures/
│   ├── normal.log           ← 50 normal nginx lines for training
│   ├── anomalous.log        ← 10 anomalous lines with known anomaly scores
│   └── malformed.log        ← malformed/unparseable lines
├── test_parser.py           ← unit tests for app/ingest/parser.py
├── test_features.py         ← unit tests for app/ingest/features.py
├── test_trainer.py          ← unit tests for app/model/trainer.py
├── test_scorer.py           ← unit tests for app/model/scorer.py
├── test_ingest_routes.py    ← integration tests for /ingest/* endpoints
├── test_model_routes.py     ← integration tests for /model/* endpoints
└── test_dashboard.py        ← integration tests for /dashboard
```

## `conftest.py` Patterns
```python
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.model import scorer

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def trained_client(tmp_path, client):
    """Client with a pre-trained model using fixture log data."""
    # Load fixture logs, POST to /model/train, return client
    ...

@pytest.fixture
def mock_model(monkeypatch):
    """Replace scorer.model_artifact with a deterministic mock."""
    fake_artifact = {
        "model": MockIsolationForest(),
        "raw_min": -0.5,
        "raw_max": 0.5,
        "training_means": {name: 0.0 for name in FEATURE_NAMES},
        "trained_at": datetime.now(timezone.utc),
        "n_samples": 100,
        "feature_names": FEATURE_NAMES,
    }
    monkeypatch.setattr(scorer, "model_artifact", fake_artifact)
```

## What To Test

### Parser tests
```python
def test_parse_nginx_valid_line():
    line = '127.0.0.1 - - [10/Oct/2024:08:12:45 +0000] "GET /api/health HTTP/1.1" 200 128'
    entry = parse_nginx_line(line)
    assert entry.status_code == 200
    assert entry.method == "GET"
    assert entry.bytes_sent == 128

def test_parse_nginx_malformed_returns_none():
    assert parse_nginx_line("this is not a log line") is None

def test_parse_json_line():
    line = '{"timestamp":"2024-10-10T08:12:45Z","remote_addr":"1.2.3.4",...}'
    entry = parse_json_line(line)
    assert entry.remote_addr == "1.2.3.4"
```

### Feature tests
```python
def test_feature_vector_shape():
    entry = make_raw_log_entry(...)
    features = extract_features(entry)
    assert features.shape == (1, 8)
    assert features.dtype == np.float64

def test_is_error_feature():
    entry = make_raw_log_entry(status_code=500)
    features = extract_features(entry)
    assert features[0][3] == 1  # is_error at index 3
    assert features[0][4] == 1  # is_server_error at index 4
```

### Route tests (use TestClient — sync)
```python
def test_score_line_returns_features(trained_client):
    resp = trained_client.post("/ingest/line", json={"raw_line": "...", "format": "nginx"})
    assert resp.status_code == 200
    data = resp.json()
    assert "anomaly_score" in data
    assert 0.0 <= data["anomaly_score"] <= 1.0

def test_score_line_before_training_returns_503(client):
    resp = client.post("/ingest/line", json={"raw_line": "..."})
    assert resp.status_code == 503
    assert resp.json()["error"] == "MODEL_NOT_TRAINED"

def test_batch_too_large_returns_413(trained_client):
    entries = [{"raw_line": "...", "format": "nginx"}] * 1001
    resp = trained_client.post("/ingest/batch", json={"entries": entries})
    assert resp.status_code == 413
```

## Coverage Target
Run with: `pytest --cov=app tests/ --cov-report=term-missing`  
Target: > 70% coverage for `app/ingest/` and `app/model/`
