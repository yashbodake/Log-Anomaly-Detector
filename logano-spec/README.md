# LogAno — AI-Powered Log Anomaly Detector

A FastAPI service that ingests Nginx/JSON logs, extracts behavioural features,
and uses scikit-learn's Isolation Forest to flag anomalous entries in real-time.
Built in 3 days as a portfolio ML engineering project.

## Quick Start

```bash
# 1. Clone and set up
git clone <repo>
cd logano
pip install -r requirements.txt
cp .env.example .env

# 2. Start the server
uvicorn app.main:app --reload --port 8000

# 3. Train the model on baseline logs
curl -X POST http://localhost:8000/model/train \
  -H "Content-Type: application/json" \
  -d '{"entries": [{"raw_line": "...", "format": "nginx"}, ...]}'

# 4. Score a log line
curl -X POST http://localhost:8000/ingest/line \
  -H "Content-Type: application/json" \
  -d '{"raw_line": "10.0.0.1 - - [10/Oct/2024:03:47:12 +0000] \"POST /admin/export HTTP/1.1\" 500 1048576", "format": "nginx"}'

# 5. Open the dashboard
open http://localhost:8000/dashboard
```

## Tech Stack
- **FastAPI 0.115** — API framework
- **scikit-learn 1.5** — Isolation Forest anomaly detection
- **pandas 2.2 + numpy 1.26** — data processing
- **Pydantic v2** — request/response validation
- **Jinja2** — HTML dashboard templating

## API Endpoints
| Method | Path | Description |
|---|---|---|
| POST | `/ingest/line` | Score a single log line |
| POST | `/ingest/batch` | Score up to 1000 log lines |
| POST | `/ingest/file` | Upload and analyse a log file |
| POST | `/model/train` | Train on baseline log data |
| GET | `/model/status` | Check if model is trained |
| GET | `/dashboard` | View flagged anomalies in browser |
| GET | `/health` | Liveness check |

Full API docs: `http://localhost:8000/docs`

## Project Structure
See `CLAUDE.md` for the full layout. Key directories:
- `app/ingest/` — log parsing and feature extraction
- `app/model/` — Isolation Forest training and scoring
- `app/dashboard/` — Jinja2 HTML dashboard
- `docs/` — full spec documents
- `tests/` — pytest test suite

## Running Tests
```bash
pytest tests/ -v
pytest --cov=app tests/ --cov-report=term-missing
```

## For AI Agents
Start by reading `CLAUDE.md` (root), then `docs/PROGRESS.md` to see what is done.
Full spec is in `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, `docs/API_SPEC.md`.
