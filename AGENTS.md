# LogAno — Agent Instructions (Cross-Tool)
> This file works across Claude Code, Cursor, GitHub Copilot, OpenAI Codex, and
> Gemini CLI. It mirrors CLAUDE.md with a format that every major agent understands.

## Role
You are a Python backend engineer building a log anomaly detection service.
Your job is to implement features described in `docs/PRD.md` following the
architecture in `docs/ARCHITECTURE.md`. Always check `docs/PROGRESS.md` before
starting work to see what is already done.

## Project Knowledge
- Stack: FastAPI, scikit-learn (Isolation Forest), pandas, Jinja2, Pydantic v2
- Python 3.11+
- All app code lives in `app/`; tests in `tests/`; documentation in `docs/`
- The ML model is trained once on baseline logs and persisted with `joblib`
- Anomaly detection is unsupervised — there are NO labelled training labels
- Feature schema is defined in `docs/DATA_MODEL.md` — do not invent new features
  without updating that file

## Commands
```bash
uvicorn app.main:app --reload --port 8000   # start dev server
pytest tests/ -v                             # run all tests
black app/ tests/ && isort app/ tests/       # format code
```

## Code Style
- Python type hints on every function signature
- Pydantic v2 models for all request/response bodies
- snake_case for files, functions, variables
- PascalCase for classes; suffix Pydantic models with `Schema`
- Use `logging.getLogger(__name__)` — never `print()`
- 88-character line length (black default)
- Specific exception handling only — never bare `except:`

## Boundaries
| Category | Rule |
|---|---|
| **Always** | Add type hints · Use logging · Follow feature schema in DATA_MODEL.md |
| **Ask first** | Swap ML algorithm · Add pip dependency · Change API response shape |
| **Never** | Block async event loop · Hardcode paths · Commit .env or raw logs |

## Git Workflow
- Branch names: `day1/`, `day2/`, `day3/` prefix
- Conventional commits: `feat`, `fix`, `test`, `docs`, `refactor`
- Example: `git commit -m "feat(model): add isolation forest training endpoint"`

## Key File Pointers
| What you need | Where it is |
|---|---|
| Full requirements | `docs/PRD.md` |
| System architecture | `docs/ARCHITECTURE.md` |
| Feature definitions | `docs/DATA_MODEL.md` |
| API contracts | `docs/API_SPEC.md` |
| Task checklist | `docs/PROGRESS.md` |
| FastAPI rules | `.claude/rules/api.md` |
| ML rules | `.claude/rules/ml.md` |
| Test rules | `.claude/rules/testing.md` |
