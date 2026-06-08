# Product Requirements Document — LogAno

## 1. Overview
LogAno is a lightweight backend service that accepts application/server logs,
extracts behavioural features, and uses an unsupervised Isolation Forest model
to flag anomalous entries. Flagged logs are displayed on a local HTML dashboard
with the top contributing features highlighted.

**Timeline**: 3 working days  
**Audience**: Portfolio demonstration / technical interview showcase  
**Primary value**: Show end-to-end ML pipeline integration with a real API

---

## 2. Goals
- G1: Accept logs in two formats — raw Nginx-style text lines and structured JSON
- G2: Extract 8 numerical features per log entry that capture anomalous behaviour
- G3: Train an Isolation Forest model on a baseline of "normal" log data
- G4: Score any incoming log entry in real-time and return an anomaly score
- G5: Display flagged entries (score above threshold) on a human-readable dashboard
- G6: Allow the model to be retrained via an API endpoint without restarting the server

## 3. Non-Goals (explicitly out of scope)
- No real-time streaming (Kafka, WebSocket, SSE)
- No user authentication or multi-tenancy
- No cloud deployment (AWS, GCP, Azure)
- No React/Vue frontend — Jinja2 HTML template only
- No persistent database — in-memory store or flat JSON file is acceptable
- No alerting integrations (Slack, PagerDuty, email)
- No support for Windows log formats or Windows Event Log

---

## 4. User Stories

### US-01: Ingest a single log line
As a developer, I want to POST a single Nginx log line to the API so that I can
get back an anomaly score without batch processing.

**Acceptance**:
- POST `/ingest/line` accepts `{"raw_line": "..."}` 
- Returns `{"score": float, "is_anomaly": bool, "features": {...}}`
- Response time < 200ms for a single entry

### US-02: Ingest a batch of log entries
As a developer, I want to POST a JSON array of log entries so that I can
analyse a log file in one request.

**Acceptance**:
- POST `/ingest/batch` accepts array of up to 1000 entries
- Returns array of scored results in the same order
- Response time < 2 seconds for 1000 entries

### US-03: View the anomaly dashboard
As a user, I want to open a browser and see a table of flagged log entries so
that I can quickly identify suspicious activity.

**Acceptance**:
- GET `/dashboard` returns an HTML page
- Table shows: timestamp, IP, status code, anomaly score, top 3 features
- Rows are sorted by anomaly score descending
- Anomaly score is colour-coded (red > 0.7, amber 0.5–0.7, green < 0.5)

### US-04: Train the model on baseline data
As a developer, I want to POST a set of "normal" log entries to train the model
so that I can establish what normal behaviour looks like for my specific service.

**Acceptance**:
- POST `/model/train` accepts JSON array of log entries or a file upload
- Returns `{"status": "trained", "n_samples": int, "trained_at": datetime}`
- Model is immediately available for scoring after training

### US-05: Check model status
As a developer, I want to GET the model status so that I can confirm training
has completed before sending scoring requests.

**Acceptance**:
- GET `/model/status` returns trained state, training timestamp, sample count
- Returns `{"trained": false}` if model has not been trained yet

### US-06: Upload a log file for bulk analysis
As a developer, I want to upload a `.log` or `.txt` file so that I can analyse
an entire historical log file in one step.

**Acceptance**:
- POST `/ingest/file` accepts multipart file upload
- Parses each line, scores it, returns summary + list of anomalies only
- Supports files up to 10MB

---

## 5. Functional Requirements

### 5.1 Log Parsing
- FR-1: The parser must handle standard Nginx combined log format
- FR-2: The parser must handle structured JSON log lines (one JSON object per line)
- FR-3: Malformed lines must be skipped with a warning logged — never crash
- FR-4: Timestamps must be normalised to UTC ISO-8601

### 5.2 Feature Extraction
- FR-5: Extract exactly the 8 features defined in `docs/DATA_MODEL.md`
- FR-6: Features must be numerical (int or float) — no categorical strings
- FR-7: Missing fields must be filled with defined default values (see DATA_MODEL.md)
- FR-8: Feature extraction must be stateless — same input always produces same output

### 5.3 Model
- FR-9: Use `sklearn.ensemble.IsolationForest` as the anomaly detection algorithm
- FR-10: Default hyperparameters: `n_estimators=100, contamination=0.05, random_state=42`
- FR-11: Model must be persisted to `data/model/isolation_forest.joblib` after training
- FR-12: On server startup, load the model from disk if it exists
- FR-13: Anomaly score must be normalised to [0, 1] range (1 = most anomalous)
- FR-14: Default anomaly threshold: 0.5 (configurable via `.env`)

### 5.4 Dashboard
- FR-15: Dashboard must render server-side using Jinja2
- FR-16: Show only entries where `is_anomaly == True`
- FR-17: Dashboard must load in under 1 second (no pagination required for MVP)
- FR-18: Include a "Clear alerts" button that empties the in-memory alert store

---

## 6. Non-Functional Requirements
- NFR-1: Single-entry scoring latency < 200ms (p99)
- NFR-2: Batch of 1000 entries < 2 seconds
- NFR-3: Server must not crash on malformed input — return HTTP 422 with detail
- NFR-4: All endpoints must return consistent JSON error shapes on failure
- NFR-5: Code coverage > 70% for `app/ingest/` and `app/model/` modules

---

## 7. Error Handling Contract
All error responses must follow this shape:
```json
{
  "error": "SHORT_ERROR_CODE",
  "detail": "Human readable explanation",
  "timestamp": "2025-01-01T00:00:00Z"
}
```

Common error codes:
| Code | HTTP Status | When |
|---|---|---|
| `MODEL_NOT_TRAINED` | 503 | Scoring before training |
| `PARSE_FAILED` | 422 | Unparseable log line |
| `BATCH_TOO_LARGE` | 413 | > 1000 entries in batch |
| `FILE_TOO_LARGE` | 413 | > 10MB file upload |
| `INVALID_FORMAT` | 422 | JSON schema mismatch |
