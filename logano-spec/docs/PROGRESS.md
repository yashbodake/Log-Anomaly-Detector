# Progress Tracker — LogAno

> **AGENT INSTRUCTION**: Update this file as you complete tasks. Change `[ ]` to `[x]`.
> Add notes under tasks if you made a different implementation decision.
> This file is the shared state between all agents and all sessions.

---

## Day 1 — Ingestion & Parsing
**Goal**: FastAPI server running, accepts logs, extracts features

### Setup
- [ ] Create `requirements.txt` with pinned versions
- [ ] Create `.env.example` with all config keys
- [ ] Create `app/config.py` using pydantic-settings
- [ ] Create `app/main.py` with FastAPI app, logging config, router registration
- [ ] Verify `uvicorn app.main:app --reload` starts without errors

### Ingest Layer
- [ ] Create `app/ingest/schemas.py` — `LogLineRequest`, `BatchRequest`, `ScoredResult`
- [ ] Create `app/ingest/parser.py` — `parse_nginx_line()`, `parse_json_line()`
  - [ ] Handle malformed lines gracefully (log warning, return None)
  - [ ] Normalise timestamps to UTC
- [ ] Create `app/ingest/features.py` — `extract_features(entry: RawLogEntry)`
  - [ ] Output shape `(1, 8)` numpy array, dtype float64
  - [ ] All 8 features per DATA_MODEL.md index order
- [ ] Create `app/ingest/router_ingest.py`
  - [ ] `POST /ingest/line` (no scoring yet — return features only)
  - [ ] `POST /ingest/batch`
  - [ ] `POST /ingest/file` (multipart upload)

### Tests — Day 1
- [ ] `tests/test_parser.py` — nginx line parsing, JSON line parsing, malformed input
- [ ] `tests/test_features.py` — feature extraction output shape and values
- [ ] Add sample log fixtures to `tests/fixtures/`

### Day 1 Done When:
- `POST /ingest/line` returns parsed features for a valid nginx log line
- Malformed lines return 422 (not 500)
- All Day 1 tests pass

---

## Day 2 — Model Training & Inference
**Goal**: Isolation Forest trained, scoring working end-to-end

### Model Layer
- [ ] Create `app/model/schemas.py` — `TrainRequest`, `TrainResult`, `ModelStatus`
- [ ] Create `app/model/trainer.py` — `train_model(feature_matrix: np.ndarray) -> dict`
  - [ ] Fit IsolationForest with configured hyperparameters
  - [ ] Compute raw_min, raw_max, training_means
  - [ ] Save model artifact to MODEL_PATH with joblib
- [ ] Create `app/model/scorer.py`
  - [ ] Module-level singleton: `model_artifact: dict | None = None`
  - [ ] `load_model_from_disk()` — called on startup
  - [ ] `score_entry(feature_vector: np.ndarray) -> float` — normalised [0,1]
  - [ ] `get_top_features(features: dict, n: int = 3) -> list[str]`
- [ ] Create `app/model/store.py` — `AlertStore` using `collections.deque(maxlen=500)`
- [ ] Create `app/model/dependencies.py` — `get_model()`, `get_store()` for FastAPI DI
- [ ] Create `app/model/router_model.py`
  - [ ] `POST /model/train`
  - [ ] `GET /model/status`
- [ ] Wire scoring into ingest endpoints (now return full `ScoredResult`)
- [ ] Wire anomalous results into AlertStore
- [ ] Add startup event in `main.py` to load model from disk

### Tests — Day 2
- [ ] `tests/test_trainer.py` — train on fixture data, verify model saved
- [ ] `tests/test_scorer.py` — mock model, test score normalisation
- [ ] `tests/test_ingest_with_model.py` — full pipeline test (parse → feature → score)
- [ ] Test `GET /model/status` before and after training

### Day 2 Done When:
- `POST /model/train` with baseline log entries returns `{"status": "trained"}`
- `POST /ingest/line` returns `anomaly_score` and `is_anomaly` in response
- `GET /model/status` reflects trained state
- Server restart reloads model from disk

---

## Day 3 — Alert Dashboard
**Goal**: Browser-viewable dashboard showing flagged anomalies

### Dashboard Layer
- [ ] Create `app/dashboard/router_dashboard.py`
  - [ ] `GET /dashboard` — render Jinja2 template
  - [ ] Accept `?min_score` and `?limit` query params
  - [ ] `POST /dashboard/clear` — clear the alert store
- [ ] Create `app/dashboard/templates/dashboard.html`
  - [ ] Table with columns: timestamp, IP, status, path, score, top features
  - [ ] Colour-coded score (red > 0.7, amber 0.5–0.7, green < 0.5)
  - [ ] "Clear alerts" button
  - [ ] Auto-refresh every 30 seconds (`<meta http-equiv="refresh" content="30">`)
  - [ ] Show total alert count and model status in header
- [ ] Add `GET /health` endpoint

### Polish
- [ ] Update `README.md` with setup instructions, demo GIF description, endpoint list
- [ ] Add sample baseline log file to `data/baseline/sample_nginx_baseline.log`
- [ ] Verify full demo flow works end-to-end (train → ingest → dashboard shows alerts)

### Tests — Day 3
- [ ] `tests/test_dashboard.py` — dashboard renders, clear endpoint works
- [ ] `tests/test_health.py` — health check response shape

### Day 3 Done When:
- `GET /dashboard` in browser shows a colour-coded table of flagged log entries
- "Clear alerts" button empties the table
- Full demo flow works: train model → POST logs → open dashboard → see alerts

---

## Implementation Notes
> Add notes here as you go — decisions made, issues encountered, deviations from spec

- (empty — fill in as you build)

---

## Final Checklist Before Calling It Done
- [ ] All Day 1, 2, 3 tasks checked off
- [ ] `pytest tests/ -v` passes with 0 failures
- [ ] Server starts cleanly from fresh clone with `pip install -r requirements.txt`
- [ ] `GET /dashboard` works in a browser
- [ ] `README.md` has complete setup + demo instructions
- [ ] No `.env`, raw logs, or `.joblib` files committed to git
