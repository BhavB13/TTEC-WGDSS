# app/main.py

from contextlib import asynccontextmanager, suppress
import asyncio
import logging
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import FastAPI
from fastapi import Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.responses import Response

from app.api.live import hub as live_hub
from app.api.router import api_router
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.core.version import VERSION
from app.database.init_db import initialize_database
from app.forecasting.runner import start_forecasting
from app.server import pages
from app.telemetry.collector import start_collector

web_folder = pages.folder()
if settings.DATABASE_AUTO_CREATE:  # the installed program has already done this
    configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s", settings.APP_NAME)
    if settings.DATABASE_AUTO_CREATE:
        initialize_database()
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
    version=VERSION,
    description="Weather-Based Generation Decision Support System",
    lifespan=lifespan,
    # The documentation pages load scripts from the internet, so they are for
    # development only.
    docs_url=None if web_folder else "/docs",
    redoc_url=None,
    openapi_url=None if web_folder else "/openapi.json",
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
        # Map pictures set their own.
        response.headers.setdefault("Cache-Control", "no-store")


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


def _from_another_site(request: Request) -> bool:
    """Whether a page elsewhere made the browser send this.

    CORS hides the answer from such a page but does not stop the request, and a
    plain-text post needs no permission first. Tools without a browser send
    neither header.
    """
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return False
    origin = request.headers.get("origin")
    if origin is None:
        return request.headers.get("sec-fetch-site", "none") not in ("same-origin", "none")
    same = urlsplit(origin).netloc.lower() == request.headers.get("host", "").lower()
    return not same and origin not in settings.cors_origins


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid4()))
    request.state.request_id = request_id
    started = perf_counter()
    try:
        if _from_another_site(request):
            response = JSONResponse({"detail": "Open WGDSS itself to do that"}, 403)
        else:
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


if web_folder:
    pages.add_pages(app, web_folder)
else:

    @app.get("/", tags=["root"])
    async def root():
        return {
            "application": settings.APP_NAME,
            "version": VERSION,
            "status": "running",
        }
