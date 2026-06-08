# ML Conventions — LogAno

> Loaded by Claude Code when working in `app/model/` directory.

## Model Singleton Pattern
The model is a module-level singleton — never instantiate it inside a request handler:
```python
# app/model/scorer.py
from sklearn.ensemble import IsolationForest
import joblib
import numpy as np

model_artifact: dict | None = None  # set by load_model_from_disk() or train_model()

def load_model_from_disk(path: str) -> bool:
    """Load model from disk. Returns True if successful, False if file not found."""
    global model_artifact
    ...

def is_trained() -> bool:
    return model_artifact is not None
```

## Feature Vector Shape Contract
- Single entry: `(1, 8)` — always 2D, never `(8,)` flat
- Batch of N: `(N, 8)`
- Dtype: always `float64`
- Feature order: fixed per DATA_MODEL.md — never reorder

```python
# Correct
features = np.array([[200, 128, 0.0, 0, 0, 2, 0, 8]], dtype=np.float64)  # shape (1, 8)

# Wrong — will break sklearn
features = np.array([200, 128, 0.0, 0, 0, 2, 0, 8], dtype=np.float64)  # shape (8,)
```

## Score Normalisation
Always use the stored `raw_min` and `raw_max` from the training artifact — never
recompute on the fly. This ensures scoring is consistent between restarts.

```python
def normalise_score(raw: float) -> float:
    raw_min = model_artifact["raw_min"]
    raw_max = model_artifact["raw_max"]
    if raw_max == raw_min:
        return 0.5  # degenerate case — all scores identical
    score = 1.0 - (raw - raw_min) / (raw_max - raw_min)
    return float(np.clip(score, 0.0, 1.0))
```

## Model Persistence
Save the full artifact dict, not just the model object:
```python
import joblib

def save_model(artifact: dict, path: str) -> None:
    """artifact must contain: model, raw_min, raw_max, training_means, trained_at, n_samples, feature_names"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(artifact, path)
```

## Hyperparameter Defaults (locked)
```python
DEFAULT_N_ESTIMATORS = 100
DEFAULT_CONTAMINATION = 0.05
DEFAULT_RANDOM_STATE = 42
```
These can be overridden by the `/model/train` request body but must default to these values.

## Minimum Training Samples
Never train on fewer than 50 samples — raise `INSUFFICIENT_SAMPLES` error.
Recommended minimum for good anomaly detection: 500+ samples.

## Thread Safety
The `model_artifact` dict is read-heavy, write-rare (only on train).
For a demo project, a simple module-level replacement is acceptable.
Do NOT use asyncio locks — model scoring is CPU-bound and runs in a thread pool.
