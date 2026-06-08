import asyncio
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from typing import List

from app.config import settings
from app.ingest.features import FEATURE_NAMES, extract_features
from app.ingest.parser import RawLogEntry, parse_log_line
from app.ingest.schemas import (
    BatchRequestSchema,
    BatchResponseSchema,
    FileUploadResponseSchema,
    LogLineRequestSchema,
    ScoredResultSchema,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ingest", tags=["ingest"])

def raise_api_error(status_code: int, error: str, detail: str):
    """Helper to raise standard error response."""
    raise HTTPException(
        status_code=status_code,
        detail={
            "error": error,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
    )

async def validate_file_size(file: UploadFile) -> bytes:
    """Validate uploaded file size against limits."""
    content = await file.read()
    limit_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(content) > limit_bytes:
        raise_api_error(413, "FILE_TOO_LARGE", f"File exceeds {settings.MAX_FILE_SIZE_MB}MB limit")
    await file.seek(0)
    return content

def entry_to_scored_result(entry: RawLogEntry) -> ScoredResultSchema:
    """Convert a RawLogEntry into a ScoredResultSchema and score it if model is trained."""
    features_arr = extract_features(entry)
    features_dict = {
        name: float(features_arr[0][i])
        for i, name in enumerate(FEATURE_NAMES)
    }

    anomaly_score = None
    is_anomaly = None
    top_features = None

    try:
        from app.model import scorer
        if scorer.is_trained():
            anomaly_score = scorer.score_entry(features_arr)
            is_anomaly = anomaly_score >= settings.ANOMALY_THRESHOLD
            top_features = scorer.get_top_features(features_dict)
    except Exception as e:
        logger.error(f"Error checking model status or scoring: {e}")

    res = ScoredResultSchema(
        raw_line=entry.raw_line,
        timestamp=entry.timestamp.isoformat().replace("+00:00", "Z"),
        remote_addr=entry.remote_addr,
        status_code=entry.status_code,
        bytes_sent=entry.bytes_sent,
        anomaly_score=anomaly_score,
        is_anomaly=is_anomaly,
        top_features=top_features,
        features=features_dict,
    )

    if res.is_anomaly:
        try:
            from app.model.store import alert_store
            alert_store.append(res)
        except Exception as e:
            logger.error(f"Failed to append alert to store: {e}")

    return res

def process_batch_sync(entries_data: List[dict]) -> List[ScoredResultSchema]:
    """CPU-bound parser and feature extractor helper for batches."""
    results = []
    for entry_data in entries_data:
        raw_line = entry_data["raw_line"]
        fmt = entry_data["format"]
        entry = parse_log_line(raw_line, fmt)
        if not entry:
            logger.warning(f"Malformed batch line skipped: {raw_line[:100]}")
            continue
        results.append(entry_to_scored_result(entry))
    return results

@router.post("/line", response_model=ScoredResultSchema)
async def score_line(request: LogLineRequestSchema) -> ScoredResultSchema:
    """Score a single log line against the anomaly model (requires model training)."""
    from app.model import scorer
    if not scorer.is_trained():
        raise_api_error(
            status_code=503,
            error="MODEL_NOT_TRAINED",
            detail="Model has not been trained. POST to /model/train first."
        )

    entry = parse_log_line(request.raw_line, request.format)
    if not entry:
        raise_api_error(422, "PARSE_FAILED", f"Could not parse log line as {request.format} format.")
    
    logger.info("Scored log entry", extra={"remote_addr": entry.remote_addr})
    return entry_to_scored_result(entry)

@router.post("/batch", response_model=BatchResponseSchema)
async def score_batch(request: BatchRequestSchema) -> BatchResponseSchema:
    """Score a batch of log lines (max 1000)."""
    from app.model import scorer
    if not scorer.is_trained():
        raise_api_error(
            status_code=503,
            error="MODEL_NOT_TRAINED",
            detail="Model has not been trained. POST to /model/train first."
        )

    if len(request.entries) > settings.MAX_BATCH_SIZE:
        raise_api_error(
            413,
            "BATCH_TOO_LARGE",
            f"Batch size {len(request.entries)} exceeds maximum of {settings.MAX_BATCH_SIZE}.",
        )

    # Convert request schemas to dicts for executor
    entries_data = [entry.model_dump() for entry in request.entries]

    # Run CPU-bound parsing & feature extraction in thread pool for batch
    loop = asyncio.get_running_loop()
    results = await loop.run_in_executor(None, process_batch_sync, entries_data)

    anomaly_count = sum(1 for r in results if r.is_anomaly)

    return BatchResponseSchema(
        total=len(results),
        anomaly_count=anomaly_count,
        results=results,
    )

@router.post("/file", response_model=FileUploadResponseSchema)
async def score_file(file: UploadFile = File(...)) -> FileUploadResponseSchema:
    """Upload a log file for bulk analysis."""
    from app.model import scorer
    if not scorer.is_trained():
        raise_api_error(
            status_code=503,
            error="MODEL_NOT_TRAINED",
            detail="Model has not been trained. POST to /model/train first."
        )

    content = await validate_file_size(file)

    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as e:
        raise_api_error(422, "INVALID_FORMAT", f"File is not valid UTF-8 text: {e}")

    lines = text.splitlines()
    total_lines = len(lines)
    parsed_lines = 0
    skipped_lines = 0
    anomalies = []

    for line in lines:
        line_str = line.strip()
        if not line_str:
            skipped_lines += 1
            continue

        # Auto-detect format
        fmt = "json" if line_str.startswith("{") and line_str.endswith("}") else "nginx"
        entry = parse_log_line(line_str, fmt)
        if not entry:
            skipped_lines += 1
            continue

        parsed_lines += 1
        res = entry_to_scored_result(entry)
        if res.is_anomaly:
            anomalies.append(res)

    return FileUploadResponseSchema(
        filename=file.filename,
        total_lines=total_lines,
        parsed_lines=parsed_lines,
        skipped_lines=skipped_lines,
        anomaly_count=len(anomalies),
        anomalies=anomalies,
    )
