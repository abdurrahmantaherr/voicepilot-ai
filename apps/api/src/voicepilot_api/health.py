"""Readiness checks: can the API reach the services it depends on?

Each check is an async function that returns normally when the dependency is usable and
raises otherwise. Checks use the real credentials, so a wrong password or API key also
shows up as "not ready".
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from functools import partial
from typing import Literal

import asyncpg
import httpx
import structlog
from redis.asyncio import Redis

from voicepilot_api.settings import Settings

CheckFn = Callable[[], Awaitable[None]]
CheckResult = Literal["ok", "error"]

log = structlog.get_logger(__name__)


async def check_postgres(settings: Settings) -> None:
    conn = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        database=settings.postgres_db,
        timeout=settings.readiness_timeout_seconds,
    )
    try:
        await conn.fetchval("SELECT 1")
    finally:
        await conn.close()


async def check_redis(settings: Settings) -> None:
    client = Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=settings.redis_password.get_secret_value(),
        socket_connect_timeout=settings.readiness_timeout_seconds,
        socket_timeout=settings.readiness_timeout_seconds,
    )
    try:
        await client.ping()
    finally:
        await client.aclose()


async def check_qdrant(settings: Settings) -> None:
    # /collections requires the API key, so this also verifies the key (unlike /readyz).
    async with httpx.AsyncClient(timeout=settings.readiness_timeout_seconds) as client:
        response = await client.get(
            f"{settings.qdrant_url.rstrip('/')}/collections",
            headers={"api-key": settings.qdrant_api_key.get_secret_value()},
        )
        response.raise_for_status()


def default_checks(settings: Settings) -> dict[str, CheckFn]:
    return {
        "postgres": partial(check_postgres, settings),
        "redis": partial(check_redis, settings),
        "qdrant": partial(check_qdrant, settings),
    }


async def run_checks(checks: Mapping[str, CheckFn], time_limit: float) -> dict[str, CheckResult]:
    """Run all checks concurrently; each one is limited to `time_limit` seconds."""

    async def run_one(name: str, check: CheckFn) -> tuple[str, CheckResult]:
        try:
            await asyncio.wait_for(check(), time_limit)
        except Exception as exc:
            # Log only the error type: driver messages can contain hosts, users or URLs.
            log.warning("readiness_check_failed", dependency=name, error_type=type(exc).__name__)
            return name, "error"
        return name, "ok"

    results = await asyncio.gather(*(run_one(name, check) for name, check in checks.items()))
    return dict(results)
