import logging
from datetime import datetime, timezone
import numpy as np
from fastapi import APIRouter, HTTPException

from app.config import settings
from app.ingest.features import extract_features
from app.ingest.parser import parse_log_line
from app.model import scorer
from app.model.schemas import TrainRequestSchema, TrainResponseSchema, ModelStatusSchema
from app.model.trainer import train_model

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/model", tags=["model"])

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

@router.post("/train", response_model=TrainResponseSchema)
async def train(request: TrainRequestSchema) -> TrainResponseSchema:
    """Train the anomaly detection model using the provided baseline log entries."""
    if len(request.entries) < 50:
        raise_api_error(
            status_code=422,
            error="INSUFFICIENT_SAMPLES",
            detail=f"Need at least 50 entries to train. Got {len(request.entries)}."
        )

    # Parse and extract features for training baseline
    feature_vectors = []
    for entry_req in request.entries:
        entry = parse_log_line(entry_req.raw_line, entry_req.format)
        if entry:
            feat = extract_features(entry)
            feature_vectors.append(feat[0])
        else:
            logger.warning(f"Failed to parse training log line: {entry_req.raw_line[:100]}")

    if len(feature_vectors) < 50:
        raise_api_error(
            status_code=422,
            error="INSUFFICIENT_SAMPLES",
            detail=f"Need at least 50 entries to train. Got {len(feature_vectors)} successfully parsed entries."
        )

    # Convert features to 2D numpy array and run trainer
    feature_matrix = np.array(feature_vectors, dtype=np.float64)
    artifact = train_model(
        feature_matrix=feature_matrix,
        model_path=settings.MODEL_PATH,
        n_estimators=request.n_estimators,
        contamination=request.contamination,
    )

    # Atomically replace in-memory singleton
    scorer.model_artifact = artifact

    trained_at_str = artifact["trained_at"].isoformat().replace("+00:00", "Z")

    return TrainResponseSchema(
        status="trained",
        n_samples=artifact["n_samples"],
        n_estimators=request.n_estimators,
        contamination=request.contamination,
        trained_at=trained_at_str,
        feature_means=artifact["training_means"]
    )

@router.get("/status", response_model=ModelStatusSchema, response_model_exclude_none=True)
async def get_status() -> ModelStatusSchema:
    """Check the status of the Isolation Forest model."""
    if not scorer.is_trained():
        return ModelStatusSchema(trained=False)

    art = scorer.model_artifact
    model = art["model"]
    trained_at_str = art["trained_at"].isoformat().replace("+00:00", "Z")

    return ModelStatusSchema(
        trained=True,
        trained_at=trained_at_str,
        n_samples=art["n_samples"],
        n_estimators=model.n_estimators,
        contamination=model.contamination,
        model_path=settings.MODEL_PATH,
    )
