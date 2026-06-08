# Architecture — LogAno

## 1. High-Level Data Flow

```
Raw Log Input
      │
      ▼
┌─────────────────┐
│  Ingest Layer   │  app/ingest/
│  (parser.py)    │  Reads raw text or JSON lines
└────────┬────────┘
         │  List[RawLogEntry]
         ▼
┌─────────────────┐
│ Feature Layer   │  app/ingest/
│ (features.py)   │  Extracts 8 numerical features
└────────┬────────┘
         │  List[FeatureVector] (numpy array)
         ▼
┌─────────────────┐
│  Model Layer    │  app/model/
│  (scorer.py)    │  IsolationForest.decision_function()
└────────┬────────┘
         │  List[ScoredEntry]
         ▼
┌─────────────────┐
│  Alert Store    │  app/model/
│  (store.py)     │  In-memory list of anomalous entries
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Dashboard      │  app/dashboard/
│  (router.py)    │  Jinja2 HTML render
└─────────────────┘
```

## 2. Module Breakdown

### `app/main.py`
- Creates the FastAPI app instance
- Registers all routers
- Loads model from disk on startup (`@app.on_event("startup")`)
- Configures logging

### `app/ingest/`
| File | Responsibility |
|---|---|
| `parser.py` | Parses Nginx text lines and JSON lines into `RawLogEntry` |
| `features.py` | Converts `RawLogEntry` → `FeatureVector` (numpy array) |
| `schemas.py` | Pydantic schemas: `LogLineRequest`, `BatchRequest`, `ScoredResult` |
| `router_ingest.py` | FastAPI router: `/ingest/line`, `/ingest/batch`, `/ingest/file` |

### `app/model/`
| File | Responsibility |
|---|---|
| `trainer.py` | Trains IsolationForest on baseline feature matrix |
| `scorer.py` | Scores a feature vector, returns normalised score + top features |
| `store.py` | In-memory alert store (thread-safe list) |
| `router_model.py` | FastAPI router: `/model/train`, `/model/status` |
| `schemas.py` | Pydantic schemas: `TrainRequest`, `TrainResult`, `ModelStatus` |

### `app/dashboard/`
| File | Responsibility |
|---|---|
| `router_dashboard.py` | GET `/dashboard` — renders Jinja2 template |
| `templates/dashboard.html` | HTML table of flagged anomalies |

### `app/config.py`
- Reads `.env` via `pydantic-settings`
- Exposes: `ANOMALY_THRESHOLD`, `MODEL_PATH`, `MAX_BATCH_SIZE`, `LOG_LEVEL`

## 3. State Management
The service holds two pieces of mutable state:
1. **Model object** — a trained `IsolationForest` instance, stored as a module-level
   singleton in `scorer.py`. Replaced atomically when retrained.
2. **Alert store** — a `collections.deque(maxlen=500)` in `store.py`. Capped to
   prevent unbounded memory growth. Cleared by the dashboard "Clear alerts" button.

Both are in-memory only. On restart, the model reloads from disk; the alert store
resets to empty. This is acceptable for a portfolio demo.

## 4. Isolation Forest — How It Works Here

Training:
```
baseline_logs → parser → features → numpy matrix (N × 8) → IsolationForest.fit()
                                                           → save with joblib
```

Scoring:
```
incoming_log → parser → features → numpy array (1 × 8) → model.decision_function()
                                                        → raw_score (negative = anomalous)
                                                        → normalise to [0, 1]
                                                        → compare to ANOMALY_THRESHOLD
```

Score normalisation formula:
```python
# sklearn decision_function returns values roughly in [-0.5, 0.5]
# We normalise so that 1.0 = most anomalous, 0.0 = most normal
normalised = 1 - (raw_score - raw_min) / (raw_max - raw_min)
# Clip to [0, 1] to handle edge cases
normalised = float(np.clip(normalised, 0.0, 1.0))
```

## 5. Dependency Injection Pattern
Use FastAPI's `Depends()` for injecting the model and store:

```python
# app/model/dependencies.py
def get_model() -> IsolationForest:
    if scorer.model is None:
        raise HTTPException(503, detail={"error": "MODEL_NOT_TRAINED", ...})
    return scorer.model

def get_store() -> AlertStore:
    return store.alert_store
```

This makes unit testing clean — tests can override `get_model` with a mock.

## 6. File Storage Layout
```
data/
├── raw/          ← raw uploaded log files (gitignored)
├── baseline/     ← curated normal logs used for training (commit a small sample)
│   └── sample_nginx_baseline.log
└── model/        ← persisted model artifact (gitignored — too large for git)
    └── isolation_forest.joblib
```

## 7. Configuration via .env
```env
ANOMALY_THRESHOLD=0.5
MODEL_PATH=data/model/isolation_forest.joblib
MAX_BATCH_SIZE=1000
MAX_FILE_SIZE_MB=10
LOG_LEVEL=INFO
ALERT_STORE_MAXLEN=500
```

## 8. Key Design Decisions & Rationale
| Decision | Rationale |
|---|---|
| Isolation Forest (not One-Class SVM) | Faster, handles high-dimensional data, no need to scale features |
| In-memory alert store (not DB) | Keeps dependencies minimal for a 3-day build |
| Jinja2 dashboard (not React) | No build step, no CORS config, renders from same FastAPI server |
| joblib for model persistence | sklearn's recommended serialisation format |
| Pydantic v2 | Better performance, cleaner validation errors in FastAPI 0.115+ |
| numpy 1.26 (not 2.x) | sklearn 1.5 compatibility — sklearn 1.5 not yet fully numpy 2.x tested |
