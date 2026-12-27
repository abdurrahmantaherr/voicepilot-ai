"""Shared test fixtures for the API.

Settings are built from explicit values with `_env_file=None`, so tests never read the
developer's real `.env`. The fake secret values below are distinctive on purpose: tests
assert they never appear in logs or responses.

Share things between test files through fixtures, not `from conftest import ...`
(pytest runs with `--import-mode=importlib`, which does not put test folders on sys.path).
"""

from collections.abc import Callable, Iterator, Mapping
from typing import Any

import pytest
from fastapi.testclient import TestClient

from voicepilot_api.health import CheckFn
from voicepilot_api.main import create_app
from voicepilot_api.settings import Settings

FAKE_SECRETS: dict[str, str] = {
    "postgres_password": "pg-fake-secret-for-tests",
    "redis_password": "redis-fake-secret-for-tests",
    "qdrant_api_key": "qdrant-fake-secret-for-tests",
}

SettingsFactory = Callable[..., Settings]
ClientFactory = Callable[..., TestClient]


async def ok_check() -> None:
    return None


@pytest.fixture
def fake_secrets() -> dict[str, str]:
    return dict(FAKE_SECRETS)


@pytest.fixture
def settings_factory() -> SettingsFactory:
    def make(**overrides: Any) -> Settings:
        # Test inputs; pydantic validates them at runtime.
        values: dict[str, Any] = {
            "env": "test",
            "postgres_user": "voicepilot",
            "postgres_db": "voicepilot",
            **FAKE_SECRETS,
            **overrides,
        }
        return Settings(_env_file=None, **values)

    return make


@pytest.fixture
def make_client(settings_factory: SettingsFactory) -> Iterator[ClientFactory]:
    """Build a TestClient; readiness checks default to fakes that always succeed."""
    clients: list[TestClient] = []

    def make(checks: Mapping[str, CheckFn] | None = None, **overrides: Any) -> TestClient:
        if checks is None:
            checks = {"postgres": ok_check, "redis": ok_check, "qdrant": ok_check}
        client = TestClient(create_app(settings_factory(**overrides), checks=checks))
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()
