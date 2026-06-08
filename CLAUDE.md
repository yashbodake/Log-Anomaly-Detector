# LogAno — AI-Powered Log Anomaly Detector
> **AGENT INSTRUCTION**: Read this entire file before writing any code. This is the
> shared memory for all agents. Every decision here is final unless explicitly changed
> in a session and then written back to this file.

## What This Project Is
A 3-day FastAPI backend service that:
1. Ingests application/server logs (Nginx, auth logs, structured JSON)
2. Extracts numerical features from those logs using pandas
3. Scores each log entry with a trained Isolation Forest model
4. Surfaces flagged anomalies on a lightweight HTML dashboard

**It is NOT**: a real-time streaming pipeline, a React SPA, a cloud-deployed system,
or a production-hardened security tool. It is a portfolio/demo project.

## Project Root Layout
```
logano/
├── CLAUDE.md                  ← you are here (agent memory root)
├── AGENTS.md                  ← cross-tool agent compatibility
├── .claude/
│   └── rules/
│       ├── api.md             ← FastAPI conventions
│       ├── ml.md              ← ML / sklearn conventions
│       └── testing.md         ← test conventions
├── docs/
│   ├── PRD.md                 ← full product requirements
│   ├── ARCHITECTURE.md        ← system design & data flow
│   ├── DATA_MODEL.md          ← feature schema, model I/O contracts
│   ├── API_SPEC.md            ← all endpoint contracts
│   └── PROGRESS.md            ← day-by-day task tracker (update as you go)
├── tests/
│   ├── fixtures/              ← sample log files for testing
│   └── ...                    ← test files mirror app/ structure
├── app/
│   ├── main.py                ← FastAPI app entry point
│   ├── ingest/                ← Day 1: log parsing & feature extraction
│   ├── model/                 ← Day 2: Isolation Forest training & scoring
│   └── dashboard/             ← Day 3: HTML dashboard route
├── data/
│   ├── raw/                   ← raw log files (gitignored)
│   └── baseline/              ← curated normal-log baseline for training
├── requirements.txt
├── .env.example
└── README.md
```

## Tech Stack (locked — do not change without updating this file)
| Layer | Library | Version |
|---|---|---|
| API | fastapi | 0.115.x |
| Server | uvicorn[standard] | 0.30.x |
| Data | pandas | 2.2.x |
| Data | numpy | 1.26.x |
| ML | scikit-learn | 1.5.x |
| Validation | pydantic | v2 |
| Templating | jinja2 | 3.1.x |
| Testing | pytest + httpx | latest |

## Naming Conventions
- Files: `snake_case.py`
- Classes: `PascalCase`
- Functions/variables: `snake_case`
- Constants: `UPPER_SNAKE_CASE`
- Pydantic models: suffix with `Schema` (e.g. `LogEntrySchema`)
- FastAPI routers: prefix with `router_` in filename (e.g. `router_ingest.py`)

## Code Style Rules
- Line length: 88 characters (black formatter default)
- Imports: stdlib → third-party → local (isort order)
- All functions must have type hints
- No bare `except:` — always catch specific exceptions
- No `print()` in app code — use Python `logging` module
- Every public function needs a one-line docstring minimum

## Git Workflow
- Branch: `day1/feature-name`, `day2/feature-name`, `day3/feature-name`
- Commit format: `feat(ingest): add nginx log parser`
- Never commit raw log files (already in .gitignore)
- Never commit `.env` (use `.env.example`)

## Commands (run from project root)
```bash
# Install
pip install -r requirements.txt

# Run dev server
uvicorn app.main:app --reload --port 8000

# Run tests
pytest tests/ -v

# Lint + format
black app/ tests/
isort app/ tests/
```

## Boundaries
**Always**: follow the naming conventions, add type hints, use the logging module
**Ask first**: change the ML algorithm, add a new dependency, change API response shape
**Never**: use synchronous blocking I/O inside async endpoints, hardcode file paths,
store raw logs in git, use `model.predict()` without checking if model is trained

## Cross-References
Full details live in docs/:
- Requirements → `docs/PRD.md`
- Architecture → `docs/ARCHITECTURE.md`
- Data & Features → `docs/DATA_MODEL.md`
- API contracts → `docs/API_SPEC.md`
- Daily tasks → `docs/PROGRESS.md`
