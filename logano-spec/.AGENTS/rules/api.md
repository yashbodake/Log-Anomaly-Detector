# FastAPI Conventions — LogAno

> Loaded by Claude Code when working in `app/` directory.
> These rules extend CLAUDE.md for API-specific work.

## Router Structure
Every router module follows this pattern:
```python
from fastapi import APIRouter, Depends, HTTPException
from app.model.dependencies import get_model, get_store

router = APIRouter(prefix="/ingest", tags=["ingest"])

@router.post("/line", response_model=ScoredResultSchema)
async def score_line(
    request: LogLineRequest,
    model=Depends(get_model),
    store=Depends(get_store),
) -> ScoredResultSchema:
    """Score a single log line against the anomaly model."""
    ...
```

## Error Raising
Always raise `HTTPException` with our standard error body:
```python
from datetime import datetime, timezone

def raise_api_error(status_code: int, error: str, detail: str):
    raise HTTPException(
        status_code=status_code,
        detail={
            "error": error,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
```

## Async Rules
- Route handlers must be `async def`
- CPU-bound work (model scoring) should run in a thread pool for large batches:
  ```python
  import asyncio
  results = await asyncio.get_event_loop().run_in_executor(None, score_batch, features)
  ```
- Never use `time.sleep()` — use `await asyncio.sleep()`

## Pydantic v2 Rules
- Use `model_config = ConfigDict(...)` not `class Config:`
- Use `model_validator` and `field_validator` not `validator`
- All schemas in `schemas.py` — never define schemas inline in router files
- Suffix all schema classes with `Schema` (e.g. `LogLineRequestSchema`)

## Logging in Routes
```python
import logging
logger = logging.getLogger(__name__)

# Use structured log messages
logger.info("Scored log entry", extra={"score": score, "is_anomaly": is_anomaly})
logger.warning("Malformed log line skipped", extra={"raw_line": raw_line[:100]})
```

## File Uploads
For multipart file uploads, always validate size before processing:
```python
from app.config import settings

async def validate_file_size(file: UploadFile):
    content = await file.read()
    if len(content) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise_api_error(413, "FILE_TOO_LARGE", f"File exceeds {settings.MAX_FILE_SIZE_MB}MB limit")
    await file.seek(0)
    return content
```
