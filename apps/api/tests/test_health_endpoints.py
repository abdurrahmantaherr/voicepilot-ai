"""/healthz (liveness) and /readyz (readiness) behaviour, using fake dependency checks."""

import asyncio
from collections.abc import Callable

from fastapi.testclient import TestClient

ClientFactory = Callable[..., TestClient]


async def ok_check() -> None:
    return None


async def failing_check() -> None:
    raise ConnectionError("dependency unreachable")


async def slow_check() -> None:
    await asyncio.sleep(5)


def test_healthz_is_ok_even_when_dependencies_are_down(make_client: ClientFactory) -> None:
    client = make_client(checks={"postgres": failing_check})

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_is_ready_when_all_dependencies_answer(make_client: ClientFactory) -> None:
    response = make_client().get("/readyz")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"postgres": "ok", "redis": "ok", "qdrant": "ok"},
    }


def test_readyz_is_503_when_one_dependency_fails(make_client: ClientFactory) -> None:
    client = make_client(checks={"postgres": failing_check, "redis": ok_check, "qdrant": ok_check})

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"postgres": "error", "redis": "ok", "qdrant": "ok"},
    }


def test_readyz_treats_a_slow_dependency_as_failed(make_client: ClientFactory) -> None:
    client = make_client(
        checks={"postgres": ok_check, "redis": slow_check, "qdrant": ok_check},
        readiness_timeout_seconds=0.05,
    )

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["checks"]["redis"] == "error"


def test_readyz_does_not_reveal_error_details(make_client: ClientFactory) -> None:
    response = make_client(checks={"postgres": failing_check}).get("/readyz")

    assert "unreachable" not in response.text
    assert "ConnectionError" not in response.text
