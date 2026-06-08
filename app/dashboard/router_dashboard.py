import os
import logging
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.model import scorer
from app.model.store import alert_store
from app.ingest.parser import parse_log_line

logger = logging.getLogger(__name__)
router = APIRouter(tags=["dashboard"])

# Setup Jinja2 templates directory relative to this file
current_dir = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(current_dir, "templates"))

@router.get("/dashboard", response_class=HTMLResponse)
async def get_dashboard(
    request: Request,
    min_score: float | None = None,
    limit: int = 100,
) -> HTMLResponse:
    """Render the HTML dashboard showing filtered anomalies from the alert store."""
    threshold = min_score if min_score is not None else settings.ANOMALY_THRESHOLD

    # Filter and enrich stored alerts
    alerts = []
    for item in alert_store:
        score = item.anomaly_score if item.anomaly_score is not None else 0.0
        if score >= threshold:
            raw = item.raw_line.strip()
            fmt = "json" if raw.startswith("{") and raw.endswith("}") else "nginx"
            parsed = parse_log_line(raw, fmt)

            method = parsed.method if parsed else "UNKNOWN"
            path = parsed.path if parsed else "UNKNOWN"

            alerts.append({
                "timestamp": item.timestamp,
                "remote_addr": item.remote_addr,
                "status_code": item.status_code,
                "bytes_sent": item.bytes_sent,
                "anomaly_score": score,
                "is_anomaly": item.is_anomaly,
                "top_features": item.top_features or [],
                "features": item.features,
                "raw_line": item.raw_line,
                "method": method,
                "path": path,
            })

    # Sort alerts by score descending
    alerts.sort(key=lambda x: x["anomaly_score"], reverse=True)

    # Apply limits
    alerts = alerts[:limit]

    # Model status details for dashboard header info
    model_trained = scorer.is_trained()
    model_status_label = "TRAINED" if model_trained else "NOT TRAINED"
    n_samples = scorer.model_artifact["n_samples"] if model_trained else 0
    trained_at = (
        scorer.model_artifact["trained_at"].isoformat().replace("+00:00", "Z")
        if model_trained
        else "N/A"
    )

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "alerts": alerts,
            "total_alerts": len(alert_store),
            "model_trained": model_trained,
            "model_status_label": model_status_label,
            "n_samples": n_samples,
            "trained_at": trained_at,
            "min_score": threshold,
            "limit": limit,
            "anomaly_threshold": settings.ANOMALY_THRESHOLD,
        },
    )

@router.post("/dashboard/clear")
async def clear_dashboard() -> RedirectResponse:
    """Clear all alerts currently inside the alert store."""
    logger.info("Clearing the in-memory alert store.")
    alert_store.clear()
    return RedirectResponse(url="/dashboard", status_code=303)
