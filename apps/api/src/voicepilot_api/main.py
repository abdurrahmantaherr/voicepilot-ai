"""FastAPI application factory.

Run locally (from the repository root, with the Compose stack up) — one command:
    uv run uvicorn voicepilot_api.main:create_app --factory
        --host 127.0.0.1 --port 8000 --no-access-log

`--no-access-log` turns off Uvicorn's plain-text access log; this app writes its own
structured one (see `request_middleware`).
"""

import re
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST
from starlette.routing import Match

from voicepilot_api import __version__
from voicepilot_api.health import CheckFn, default_checks, run_checks
from voicepilot_api.logging_config import configure_logging
from voicepilot_api.metrics import UNMATCHED_ROUTE, Metrics
from voicepilot_api.settings import Settings

REQUEST_ID_HEADER = "X-Request-Id"
# Accept a caller's request ID only if it is short and harmless to log.
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

log = structlog.get_logger(__name__)


def _route_template(request: Request) -> str:
    """The matched route's path template (e.g. `/readyz`), or `unmatched`."""
    for route in request.app.router.routes:
        match, _ = route.matches(request.scope)
        if match == Match.FULL:
            return str(getattr(route, "path", UNMATCHED_ROUTE))
    return UNMATCHED_ROUTE


def create_app(
    settings: Settings | None = None,
    checks: Mapping[str, CheckFn] | None = None,
) -> FastAPI:
    settings = settings if settings is not None else Settings()
    configure_logging(settings.log_level)
    metrics = Metrics()
    readiness_checks = checks if checks is not None else default_checks(settings)

    app = FastAPI(
        title="VoicePilot API",
        version=__version__,
        # Interactive API docs only outside production.
        docs_url=None if settings.env == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.env == "production" else "/openapi.json",
    )

    @app.middleware("http")
    async def request_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _VALID_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        route = _route_template(request)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
        finally:
            duration = time.perf_counter() - started
            metrics.http_requests.labels(request.method, route, str(status)).inc()
            metrics.http_request_duration.labels(request.method, route).observe(duration)
            log.info(
                "http_request",
                method=request.method,
                route=route,
                status=status,
                duration_ms=round(duration * 1000, 2),
            )
            structlog.contextvars.clear_contextvars()
        response.headers[REQUEST_ID_HEADER] = request_id
        return response

    @app.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        """Liveness: the process is up. Never touches other services."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["health"])
    async def readyz() -> JSONResponse:
        """Readiness: 200 if Postgres, Redis and Qdrant all answer, otherwise 503."""
        results = await run_checks(readiness_checks, settings.readiness_timeout_seconds)
        ready = all(result == "ok" for result in results.values())
        return JSONResponse(
            status_code=200 if ready else 503,
            content={"status": "ready" if ready else "not_ready", "checks": results},
        )

    @app.get("/metrics", include_in_schema=False)
    async def prometheus_metrics() -> Response:
        return Response(content=metrics.render(), media_type=CONTENT_TYPE_LATEST)

    return app
