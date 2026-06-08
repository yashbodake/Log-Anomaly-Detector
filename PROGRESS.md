# Progress Tracker — LogAno

> **AGENT INSTRUCTION**: Update this file as you complete tasks. Change `[ ]` to `[x]`.
> Add notes under tasks if you made a different implementation decision.
> This file is the shared state between all agents and all sessions.

---

## Day 1 — Ingestion & Parsing
**Goal**: FastAPI server running, accepts logs, extracts features

### Setup
- [x] Create `requirements.txt` with pinned versions
- [x] Create `.env.example` with all config keys
- [x] Create `app/config.py` using pydantic-settings
- [x] Create `app/main.py` with FastAPI app, logging config, router registration
- [x] Verify `uvicorn app.main:app --reload` starts without errors

### Ingest Layer
- [x] Create `app/ingest/schemas.py` — `LogLineRequest`, `BatchRequest`, `ScoredResult`
- [x] Create `app/ingest/parser.py` — `parse_nginx_line()`, `parse_json_line()`
  - [x] Handle malformed lines gracefully (log warning, return None)
  - [x] Normalise timestamps to UTC
- [x] Create `app/ingest/features.py` — `extract_features(entry: RawLogEntry)`
  - [x] Output shape `(1, 8)` numpy array, dtype float64
  - [x] All 8 features per DATA_MODEL.md index order
- [x] Create `app/ingest/router_ingest.py`
  - [x] `POST /ingest/line` (no scoring yet — return features only)
  - [x] `POST /ingest/batch`
  - [x] `POST /ingest/file` (multipart upload)

### Tests — Day 1
- [x] `tests/test_parser.py` — nginx line parsing, JSON line parsing, malformed input
- [x] `tests/test_features.py` — feature extraction output shape and values
- [x] Add sample log fixtures to `tests/fixtures/`

### Day 1 Done When:
- [x] `POST /ingest/line` returns parsed features for a valid nginx log line
- [x] Malformed lines return 422 (not 500)
- [x] All Day 1 tests pass

---

## Day 2 — Model Training & Inference
**Goal**: Isolation Forest trained, scoring working end-to-end

### Model Layer
- [x] Create `app/model/schemas.py` — `TrainRequest`, `TrainResult`, `ModelStatus`
- [x] Create `app/model/trainer.py` — `train_model(feature_matrix: np.ndarray) -> dict`
  - [x] Fit IsolationForest with configured hyperparameters
  - [x] Compute raw_min, raw_max, training_means
  - [x] Save model artifact to MODEL_PATH with joblib
- [x] Create `app/model/scorer.py`
  - [x] Module-level singleton: `model_artifact: dict | None = None`
  - [x] `load_model_from_disk()` — called on startup
  - [x] `score_entry(feature_vector: np.ndarray) -> float` — normalised [0,1]
  - [x] `get_top_features(features: dict, n: int = 3) -> list[str]`
- [x] Create `app/model/store.py` — `AlertStore` using `collections.deque(maxlen=500)`
- [x] Create `app/model/dependencies.py` — `get_model()`, `get_store()` for FastAPI DI
- [x] Create `app/model/router_model.py`
  - [x] `POST /model/train`
  - [x] `GET /model/status`
- [x] Wire scoring into ingest endpoints (now return full `ScoredResult`)
- [x] Wire anomalous results into AlertStore
- [x] Add startup event in `main.py` to load model from disk

### Tests — Day 2
- [x] `tests/test_trainer.py` — train on fixture data, verify model saved
- [x] `tests/test_scorer.py` — mock model, test score normalisation
- [x] `tests/test_ingest_with_model.py` — full pipeline test (parse → feature → score)
- [x] Test `GET /model/status` before and after training

### Day 2 Done When:
- [x] `POST /model/train` with baseline log entries returns `{"status": "trained"}`
- [x] `POST /ingest/line` returns `anomaly_score` and `is_anomaly` in response
- [x] `GET /model/status` reflects trained state
- [x] Server restart reloads model from disk

---

## Day 3 — Alert Dashboard
**Goal**: Browser-viewable dashboard showing flagged anomalies

### Dashboard Layer
- [x] Create `app/dashboard/router_dashboard.py`
  - [x] `GET /dashboard` — render Jinja2 template
  - [x] Accept `?min_score` and `?limit` query params
  - [x] `POST /dashboard/clear` — clear the alert store
- [x] Create `app/dashboard/templates/dashboard.html`
  - [x] Table with columns: timestamp, IP, status, path, score, top features
  - [x] Colour-coded score (red > 0.7, amber 0.5–0.7, green < 0.5)
  - [x] "Clear alerts" button
  - [x] Auto-refresh every 30 seconds (`<meta http-equiv="refresh" content="30">`)
  - [x] Show total alert count and model status in header
- [x] Add `GET /health` endpoint

### Polish
- [x] Update `README.md` with setup instructions, demo GIF description, endpoint list
- [x] Add sample baseline log file to `data/baseline/sample_nginx_baseline.log`
- [x] Verify full demo flow works end-to-end (train → ingest → dashboard shows alerts)

### Tests — Day 3
- [x] `tests/test_dashboard.py` — dashboard renders, clear endpoint works
- [x] `tests/test_health.py` — health check response shape

### Day 3 Done When:
- [x] `GET /dashboard` in browser shows a colour-coded table of flagged log entries
- [x] "Clear alerts" button empties the table
- [x] Full demo flow works: train model → POST logs → open dashboard → see alerts

---

## Implementation Notes
> Add notes here as you go — decisions made, issues encountered, deviations from spec

- Day 2: Added validation for minimum training samples (50) in `/model/train` before parsing features and after feature extraction, raising `422 INSUFFICIENT_SAMPLES` to conform with the API specification.
- Day 2: Added `response_model_exclude_none=True` on the `/model/status` endpoint to match the API contract that returns `{"trained": false}` without empty/null keys when not trained.
- Day 2: Wrote complete test suites for `test_trainer.py`, `test_scorer.py`, `test_ingest_with_model.py` and updated `test_ingest_routes.py` with mock training to achieve 92% coverage for `app/ingest` and `app/model`.
- Day 3: Implemented a responsive glassmorphic dark-theme dashboard. Moved status text styling logic into standard CSS classes (instead of inline style Jinja blocks) to keep style rules clean and warning-free.
- Day 3: Wrote comprehensive integration test suites for the dashboard and health check routes, achieving 93% code coverage with 0 test failures and 0 warnings.

---

## Final Checklist Before Calling It Done
- [x] All Day 1, 2, 3 tasks checked off
- [x] `pytest tests/ -v` passes with 0 failures
- [x] Server starts cleanly from fresh clone with `pip install -r requirements.txt`
- [x] `GET /dashboard` works in a browser
- [x] `README.md` has complete setup + demo instructions
- [x] No `.env`, raw logs, or `.joblib` files committed to git
