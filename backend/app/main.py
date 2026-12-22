# app/main.py

from contextlib import asynccontextmanager, suppress
import asyncio
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI
from fastapi import Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.responses import Response

from app.api.live import hub as live_hub
from app.api.dashboard import router as dashboard_router
from app.api.storm import router as storm_router
from app.api.router import api_router
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.database.init_db import initialize_database
from app.services.calibration_import_service import CalibrationImportService
from app.services.demo_replay_service import DemoReplayService
from app.services.frozen_snapshot_model_service import FrozenSnapshotModelService
from app.forecasting.runner import start_forecasting
from app.telemetry.collector import start_collector

configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s", settings.APP_NAME)
    if settings.DATABASE_AUTO_CREATE:
        initialize_database()

    if settings.CALIBRATION_AUTO_IMPORT and settings.CALIBRATION_DATA_ZIP_PATH:
        import_service = CalibrationImportService()
        try:
            import_service.import_archive_if_present(settings.CALIBRATION_DATA_ZIP_PATH)
        except Exception:  # pragma: no cover - startup resilience
            logger.exception("Calibration import skipped")
    if settings.DEMO_REPLAY_ENABLED and settings.DEMO_REPLAY_AUTO_SEED:
        try:
            row_count = DemoReplayService().ensure_seeded()
            logger.info("Demo replay dataset ready with %s hourly observations", row_count)
        except Exception:  # pragma: no cover - startup resilience
            logger.exception("Demo replay dataset initialization skipped")
    artifact_path = settings.FROZEN_DEMAND_MODEL_ARTIFACT_PATH.strip()
    if artifact_path:
        try:
            metadata = FrozenSnapshotModelService(artifact_path).metadata()
            logger.info(
                "Frozen demand artifact preload status: %s (%s)",
                metadata.status,
                metadata.artifact_hash or "no hash",
            )
        except Exception:  # pragma: no cover - startup resilience
            logger.exception("Frozen demand artifact preload skipped")
    tasks = [task for task in (start_collector(), start_forecasting()) if task is not None]
    tasks.append(asyncio.create_task(live_hub.run(), name="live-picture"))
    yield
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="Weather-Based Generation Decision Support System",
    lifespan=lifespan,
)
# The application is never constructed in debug mode. Starlette's debug path
# returns a traceback to the client and bypasses the unhandled-exception
# handler below, so error responses would lose their security headers.

# A wildcard origin and credentialed requests cannot be combined safely, so a
# configured "*" disables credentials rather than being silently discarded.
if settings.cors_allow_all_origins:
    logger.warning(
        "CORS_ALLOWED_ORIGINS contains '*'. Allowing all origins and disabling "
        "credentialed cross-origin requests. Do not use this in production."
    )
    _cors_allow_origins = ["*"]
    _cors_allow_credentials = False
else:
    _cors_allow_origins = settings.cors_origins
    _cors_allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_allow_origins,
    allow_credentials=_cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _apply_response_headers(
    response: Response,
    request: Request,
    request_id: str,
) -> None:
    """Apply correlation and security headers to any outbound response.

    Shared by the logging middleware and the unhandled-exception handler so
    that error responses carry the same headers as successful ones.
    """
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> Response:
    """Return a headed 500 response instead of a bare unheaded error.

    Starlette re-raises after this handler runs, so server-side logging and
    test propagation are unchanged.
    """
    request_id = getattr(request.state, "request_id", None) or str(uuid4())
    response = JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "request_id": request_id},
    )
    _apply_response_headers(response, request, request_id)
    return response


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid4()))
    request.state.request_id = request_id
    started = perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            "Unhandled request error",
            extra={"request_id": request_id, "method": request.method, "path": request.url.path},
        )
        raise
    duration_ms = round((perf_counter() - started) * 1000, 2)
    _apply_response_headers(response, request, request_id)
    logger.info(
        "Request completed",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    return response

app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX,
)

# Backward-compatible aliases used by the current frontend. New integrations
# should use the versioned routes under API_V1_PREFIX.
app.include_router(
    dashboard_router,
    prefix="/api",
    tags=["dashboard"],
    include_in_schema=False,
)

app.include_router(
    storm_router,
    prefix="/api",
    tags=["storm"],
    include_in_schema=False,
)


@app.get("/", tags=["root"])
async def root():
    return {
        "application": settings.APP_NAME,
        "version": "0.1.0",
        "status": "running",
    }
