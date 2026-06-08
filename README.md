# LogAno — AI-Powered Log Anomaly Detector

LogAno is a lightweight FastAPI-based backend service designed to parse application and server logs (Nginx combined logs or structured JSON lines), extract behavioral metrics, and use an unsupervised Isolation Forest model to score and flag anomalous entries in real-time. Flagged anomalies are displayed on a beautiful glassmorphic HTML dashboard.

---

## High-Level Architecture

```
Raw Log Input
      │
      ▼
┌───────────────┐
│ Ingest Layer  │  ← app/ingest/parser.py (Nginx combined or JSON line format)
└───────┬───────┘
        │ RawLogEntry
        ▼
┌───────────────┐
│ Feature Layer │  ← app/ingest/features.py (8-dimensional feature vectors)
└───────┬───────┘
        │ NumPy Matrix
        ▼
┌───────────────┐
│  Model Layer  │  ← app/model/scorer.py (Isolation Forest & Normalization)
└───────┬───────┘
        │ ScoredResult
        ▼
┌───────────────┐
│  Alert Store  │  ← app/model/store.py (Thread-safe collection.deque)
└───────┬───────┘
        │
        ▼
┌───────────────┐
│   Dashboard   │  ← app/dashboard/ (Server-side Jinja2 Rendered HTML)
└───────────────┘
```

---

## Quick Start

### 1. Setup Environment
```bash
# Clone the repository
git clone <repo-url>
cd logano

# Create virtual environment and install requirements
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Create environment configuration
cp .env.example .env
```

### 2. Start the FastAPI Dev Server
```bash
uvicorn app.main:app --reload --port 8000
```
The application will be running at `http://localhost:8000`.

### 3. Train the Model on Baseline Logs
The server requires a trained model to score logs. We provide a baseline log file at `data/baseline/sample_nginx_baseline.log` (50 lines of typical server traffic).

You can train the model by uploading the baseline data:
```bash
# Extract raw nginx lines from sample log and train
curl -X POST http://localhost:8000/model/train \
  -H "Content-Type: application/json" \
  -d "{\"entries\": [$(awk '{print "{\"raw_line\": \"" $0 "\", \"format\": \"nginx\"},"}' data/baseline/sample_nginx_baseline.log | sed '$s/,$//')]}"
```
Alternatively, check `/model/status` in the browser or terminal to confirm training is complete:
```bash
curl http://localhost:8000/model/status
```

### 4. Send Log Lines for Inference Scoring
```bash
# Score a normal line
curl -X POST http://localhost:8000/ingest/line \
  -H "Content-Type: application/json" \
  -d '{"raw_line": "192.168.1.10 - - [08/Jun/2026:09:00:01 +0000] \"GET /api/health HTTP/1.1\" 200 128", "format": "nginx"}'

# Score an anomalous line (spikes payload size, returns 500 status code at 3 AM)
curl -X POST http://localhost:8000/ingest/line \
  -H "Content-Type: application/json" \
  -d '{"raw_line": "10.0.0.99 - - [08/Jun/2026:03:00:00 +0000] \"POST /api/v1/admin/export/secrets HTTP/1.1\" 500 9999999", "format": "nginx"}'
```

### 5. Access the Glassmorphic Dashboard
Open your browser and navigate to:
**`http://localhost:8000/dashboard`**

Here you will see the model status details, detection thresholds, total alert counters, and a sorted table of all currently identified anomalies with their highest deviating features.

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| **POST** | `/ingest/line` | Score a single log line (Nginx/JSON) |
| **POST** | `/ingest/batch` | Score a batch of up to 1000 log lines |
| **POST** | `/ingest/file` | Upload a log file for bulk analysis |
| **POST** | `/model/train` | Train model on a baseline array of log lines |
| **GET** | `/model/status` | Retrieve status of model training & hyperparameters |
| **GET** | `/dashboard` | Render HTML dashboard of flagged anomalies |
| **POST** | `/dashboard/clear` | Reset and empty the alert store |
| **GET** | `/health` | Service liveness, uptime, and stats check |

OpenAPI documentation is available at `http://localhost:8000/docs`.

---

## Running Tests

Verify the entire system using the pytest suite:
```bash
# Run all tests
PYTHONPATH=. pytest tests/ -v

# Check coverage metrics (NFR requires >70% coverage)
PYTHONPATH=. pytest --cov=app/ingest --cov=app/model tests/
```
