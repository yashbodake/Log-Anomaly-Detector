import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import settings
from app.ingest.router_ingest import router as ingest_router
from app.model.router_model import router as model_router
from app.dashboard.router_dashboard import router as dashboard_router

# Configure logging using standard library logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Track startup time for health check uptime
STARTUP_TIME = time.time()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for application startup and shutdown."""
    logger.info("Starting LogAno service...")
    try:
        from app.model.scorer import load_model_from_disk
        # Load model from disk if it exists
        success = load_model_from_disk(settings.MODEL_PATH)
        if success:
            logger.info("Model loaded successfully on startup.")
        else:
            logger.warning("No pre-trained model found on startup. Model needs to be trained.")
    except Exception as e:
        logger.warning(f"Could not load model on startup: {e}")
        
    yield
    logger.info("Shutting down LogAno service...")

app = FastAPI(
    title="LogAno",
    description="AI-Powered Log Anomaly Detector",
    version="1.0.0",
    lifespan=lifespan,
)

# Custom exception handler for HTTPExceptions to match PRD error contract
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    # If detail is already formatted as our error shape, return it directly
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.detail,
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "HTTP_ERROR",
            "detail": str(exc.detail),
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        },
    )

# Custom exception handler for validation errors to match PRD error contract
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    detail_msg = "; ".join([f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in errors])
    
    # Check if this represents invalid format/schema mismatch
    return JSONResponse(
        status_code=422,
        content={
            "error": "INVALID_FORMAT",
            "detail": f"Request validation failed: {detail_msg}",
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        },
    )

# Register routers
app.include_router(ingest_router)
app.include_router(model_router)
app.include_router(dashboard_router)

# Health endpoint (liveness check)
@app.get("/health", tags=["health"])
async def health():
    """Liveness check for the service."""
    trained = False
    alert_count = 0
    try:
        from app.model.scorer import is_trained
        from app.model.store import alert_store
        trained = is_trained()
        alert_count = len(alert_store) if alert_store else 0
    except Exception:
        pass
        
    uptime = int(time.time() - STARTUP_TIME)
    
    return {
        "status": "ok",
        "model_trained": trained,
        "alert_count": alert_count,
        "uptime_seconds": uptime,
    }
