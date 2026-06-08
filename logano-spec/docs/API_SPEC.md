# API Specification — LogAno

Base URL (local dev): `http://localhost:8000`  
All request/response bodies: `application/json` unless noted.  
All timestamps: UTC ISO-8601 string (`2024-10-10T08:12:45Z`)

---

## Ingest Endpoints

### POST `/ingest/line`
Score a single raw log line.

**Request body**:
```json
{
  "raw_line": "192.168.1.1 - - [10/Oct/2024:08:12:45 +0000] \"GET /api/health HTTP/1.1\" 200 128",
  "format": "nginx"
}
```
`format` field: `"nginx"` | `"json"` (default: `"nginx"`)

**Success response — 200**:
```json
{
  "raw_line": "192.168.1.1 - - [10/Oct/2024:08:12:45 +0000] ...",
  "timestamp": "2024-10-10T08:12:45Z",
  "remote_addr": "192.168.1.1",
  "status_code": 200,
  "bytes_sent": 128,
  "anomaly_score": 0.12,
  "is_anomaly": false,
  "top_features": ["bytes_sent", "request_time", "hour_of_day"],
  "features": {
    "status_code": 200,
    "bytes_sent": 128,
    "request_time": 0.0,
    "is_error": 0,
    "is_server_error": 0,
    "path_depth": 2,
    "method_encoded": 0,
    "hour_of_day": 8
  }
}
```

**Error — 503 (model not trained)**:
```json
{
  "error": "MODEL_NOT_TRAINED",
  "detail": "Model has not been trained. POST to /model/train first.",
  "timestamp": "2024-10-10T08:12:45Z"
}
```

**Error — 422 (parse failed)**:
```json
{
  "error": "PARSE_FAILED",
  "detail": "Could not parse log line as nginx format.",
  "timestamp": "2024-10-10T08:12:45Z"
}
```

---

### POST `/ingest/batch`
Score a batch of log lines (max 1000).

**Request body**:
```json
{
  "entries": [
    {"raw_line": "...", "format": "nginx"},
    {"raw_line": "{\"timestamp\": ...}", "format": "json"}
  ]
}
```

**Success response — 200**:
```json
{
  "total": 2,
  "anomaly_count": 1,
  "results": [
    { /* same shape as /ingest/line response */ },
    { /* same shape as /ingest/line response */ }
  ]
}
```

**Error — 413 (too many entries)**:
```json
{
  "error": "BATCH_TOO_LARGE",
  "detail": "Batch size 1500 exceeds maximum of 1000.",
  "timestamp": "..."
}
```

---

### POST `/ingest/file`
Upload a `.log` or `.txt` file for bulk analysis.

**Request**: `multipart/form-data`  
Field name: `file`  
Max size: 10MB  
Assumed format: one log line per line, auto-detected (nginx or json)

**Success response — 200**:
```json
{
  "filename": "access.log",
  "total_lines": 5420,
  "parsed_lines": 5398,
  "skipped_lines": 22,
  "anomaly_count": 47,
  "anomalies": [
    { /* same shape as /ingest/line response, only anomalous entries */ }
  ]
}
```

---

## Model Endpoints

### POST `/model/train`
Train the Isolation Forest model on provided baseline log entries.

**Request body**:
```json
{
  "entries": [
    {"raw_line": "...", "format": "nginx"},
    ...
  ],
  "n_estimators": 100,
  "contamination": 0.05
}
```
`n_estimators` default: 100  
`contamination` default: 0.05  
`entries` minimum: 50 (returns 422 if fewer)

**Success response — 200**:
```json
{
  "status": "trained",
  "n_samples": 3200,
  "n_estimators": 100,
  "contamination": 0.05,
  "trained_at": "2024-10-10T09:00:00Z",
  "feature_means": {
    "status_code": 200.4,
    "bytes_sent": 1842.3,
    "request_time": 0.054,
    "is_error": 0.02,
    "is_server_error": 0.005,
    "path_depth": 2.8,
    "method_encoded": 0.3,
    "hour_of_day": 12.1
  }
}
```

**Error — 422 (too few samples)**:
```json
{
  "error": "INSUFFICIENT_SAMPLES",
  "detail": "Need at least 50 entries to train. Got 12.",
  "timestamp": "..."
}
```

---

### GET `/model/status`
Check whether the model is trained and ready.

**Success response — 200 (trained)**:
```json
{
  "trained": true,
  "trained_at": "2024-10-10T09:00:00Z",
  "n_samples": 3200,
  "n_estimators": 100,
  "contamination": 0.05,
  "model_path": "data/model/isolation_forest.joblib"
}
```

**Response — 200 (not trained)**:
```json
{
  "trained": false
}
```

---

## Dashboard Endpoint

### GET `/dashboard`
Returns an HTML page (not JSON). Opens in browser.

**Response**: `text/html`  
Content: Jinja2-rendered table of all current anomalies in the alert store.

**Query params** (optional):
- `?min_score=0.5` — filter by minimum anomaly score (default: ANOMALY_THRESHOLD)
- `?limit=100` — max rows to display (default: 100)

---

## Health Check

### GET `/health`
Liveness check for the service.

**Response — 200**:
```json
{
  "status": "ok",
  "model_trained": true,
  "alert_count": 47,
  "uptime_seconds": 3621
}
```

---

## OpenAPI
FastAPI auto-generates OpenAPI docs at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Raw JSON: `http://localhost:8000/openapi.json`
