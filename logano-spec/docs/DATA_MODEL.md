# Data Model — LogAno

## 1. Raw Log Formats Supported

### Format A — Nginx Combined Log
```
127.0.0.1 - frank [10/Oct/2024:13:55:36 -0700] "GET /api/v1/users HTTP/1.1" 200 2326
```
Fields (positional):
1. `remote_addr` — client IP address
2. `-` — ident (ignored)
3. `remote_user` — auth user (often `-`)
4. `time_local` — timestamp with timezone
5. `request` — full request line (`METHOD /path HTTP/version`)
6. `status` — HTTP status code (integer)
7. `body_bytes_sent` — response size in bytes

### Format B — Structured JSON (one object per line)
```json
{
  "timestamp": "2024-10-10T13:55:36Z",
  "remote_addr": "127.0.0.1",
  "method": "GET",
  "path": "/api/v1/users",
  "status": 200,
  "bytes": 2326,
  "request_time": 0.045
}
```

---

## 2. Internal Data Model — `RawLogEntry`

After parsing, every log line becomes a `RawLogEntry` regardless of input format:

```python
@dataclass
class RawLogEntry:
    timestamp: datetime          # UTC-normalised
    remote_addr: str             # IP string, e.g. "127.0.0.1"
    method: str                  # HTTP method, e.g. "GET"
    path: str                    # URL path, e.g. "/api/v1/users"
    status_code: int             # e.g. 200, 404, 500
    bytes_sent: int              # response size in bytes
    request_time: float          # seconds (default 0.0 if not available)
    raw_line: str                # original unparsed line (for display)
```

---

## 3. Feature Vector — The 8 Features

> CRITICAL: This is the contract between the ingest layer and the model layer.
> Do not add, remove, or rename features without updating this table AND
> retraining the model. Feature index order must be preserved.

| Index | Name | Type | Description | Default if missing |
|---|---|---|---|---|
| 0 | `status_code` | int | HTTP status code | 200 |
| 1 | `bytes_sent` | int | Response body size in bytes | 0 |
| 2 | `request_time` | float | Time to serve request in seconds | 0.0 |
| 3 | `is_error` | int | 1 if status_code >= 400, else 0 | 0 |
| 4 | `is_server_error` | int | 1 if status_code >= 500, else 0 | 0 |
| 5 | `path_depth` | int | Number of `/` segments in path | 1 |
| 6 | `method_encoded` | int | GET=0, POST=1, PUT=2, DELETE=3, other=4 | 0 |
| 7 | `hour_of_day` | int | UTC hour (0–23) — captures time-of-day patterns | 0 |

Feature vector shape per entry: `(1, 8)` numpy array of dtype `float64`.
Batch of N entries: `(N, 8)` numpy array.

### Feature Rationale
- `status_code` + `is_error` + `is_server_error`: captures error rate spikes
- `bytes_sent`: unusually large or zero responses can indicate data exfiltration or errors
- `request_time`: slow requests may indicate brute force, scraping, or resource exhaustion
- `path_depth`: deeply nested paths are unusual in most APIs
- `method_encoded`: sudden spike in DELETE or PUT requests is anomalous
- `hour_of_day`: 3am traffic on a B2B service is suspicious

### Feature Extraction Code Contract
```python
def extract_features(entry: RawLogEntry) -> np.ndarray:
    """
    Convert a RawLogEntry to a (1, 8) feature vector.
    Returns numpy array of dtype float64.
    Feature order is fixed — see DATA_MODEL.md index table.
    """
    ...
    return np.array([[f0, f1, f2, f3, f4, f5, f6, f7]], dtype=np.float64)
```

---

## 4. Model Input / Output Contract

### Input to `IsolationForest.fit()`
- Shape: `(N, 8)` numpy array where N = number of baseline log entries
- Dtype: `float64`
- N should be at least 500 entries for reasonable anomaly detection

### Output of `model.decision_function(X)`
- Returns raw scores; **negative values are anomalies** in sklearn's convention
- Typical range: roughly `[-0.5, 0.5]`

### Normalised Score
After scoring, convert to `[0, 1]` where 1 = most anomalous:
```python
# These bounds are computed on the training set and saved alongside the model
raw_min: float   # minimum decision_function score seen during training
raw_max: float   # maximum decision_function score seen during training

def normalise(raw_score: float, raw_min: float, raw_max: float) -> float:
    score = 1.0 - (raw_score - raw_min) / (raw_max - raw_min)
    return float(np.clip(score, 0.0, 1.0))
```

---

## 5. `ScoredEntry` — The Final Output Shape

```python
@dataclass
class ScoredEntry:
    raw_line: str            # original log line (for display)
    timestamp: datetime      # UTC
    remote_addr: str
    status_code: int
    bytes_sent: int
    anomaly_score: float     # normalised [0, 1]
    is_anomaly: bool         # True if anomaly_score >= ANOMALY_THRESHOLD
    top_features: list[str]  # up to 3 feature names with highest absolute values
    features: dict[str, float]  # all 8 feature values (for debugging)
```

### Top Features Calculation
"Top features" are the feature names with the highest absolute deviation from
the training set mean. This gives the user a hint about WHY the entry was flagged.

```python
# training_means: dict[str, float] — mean of each feature on training set
# Saved alongside the model in the joblib file
def get_top_features(
    features: dict[str, float],
    training_means: dict[str, float],
    n: int = 3
) -> list[str]:
    deviations = {
        name: abs(val - training_means[name])
        for name, val in features.items()
    }
    return sorted(deviations, key=deviations.get, reverse=True)[:n]
```

---

## 6. Model Artifact — What Gets Saved to Disk

The joblib file contains a single dict:
```python
{
    "model": IsolationForest,      # trained model object
    "raw_min": float,              # for score normalisation
    "raw_max": float,              # for score normalisation
    "training_means": dict,        # feature name → mean value
    "trained_at": datetime,        # UTC timestamp of training
    "n_samples": int,              # number of training samples
    "feature_names": list[str],    # ordered list matching feature index
}
```

---

## 7. Sample Log Lines (for testing)

Normal Nginx line:
```
192.168.1.1 - - [10/Oct/2024:08:12:45 +0000] "GET /api/health HTTP/1.1" 200 128
```

Anomalous line (500 error, huge response, 3am):
```
10.0.0.99 - - [10/Oct/2024:03:47:12 +0000] "POST /admin/export HTTP/1.1" 500 1048576
```

Normal JSON line:
```json
{"timestamp":"2024-10-10T08:12:45Z","remote_addr":"192.168.1.1","method":"GET","path":"/api/health","status":200,"bytes":128,"request_time":0.012}
```
