"""/readyz against real Postgres, Redis and Qdrant (Phase 2.3 acceptance test).

Starts throwaway containers with testcontainers (not the developer's Compose stack), using
the exact image versions pinned in infra/compose/docker-compose.yml so tests and the local
stack never drift apart. Requires Docker. Skip with: uv run pytest -m "not integration"
"""

from collections.abc import Callable, Iterator
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from testcontainers.community.postgres import PostgresContainer
from testcontainers.community.qdrant import QdrantContainer
from testcontainers.community.redis import RedisContainer

from voicepilot_api.main import create_app
from voicepilot_api.settings import Settings

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPOSE_FILE = REPO_ROOT / "infra" / "compose" / "docker-compose.yml"

SettingsFactory = Callable[..., Settings]


def compose_image(service: str) -> str:
    compose = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    return str(compose["services"][service]["image"])


@dataclass
class Dependencies:
    postgres: PostgresContainer
    redis: RedisContainer
    qdrant: QdrantContainer

    def connection_settings(self) -> dict[str, object]:
        return {
            "postgres_host": self.postgres.get_container_host_ip(),
            "postgres_port": int(self.postgres.get_exposed_port(5432)),
            "redis_host": self.redis.get_container_host_ip(),
            "redis_port": int(self.redis.get_exposed_port(6379)),
            "qdrant_url": (
                f"http://{self.qdrant.get_container_host_ip()}:{self.qdrant.get_exposed_port(6333)}"
            ),
        }


@pytest.fixture(scope="module")
def dependencies() -> Iterator[Dependencies]:
    # Credentials must match FAKE_SECRETS in conftest.py (used by `settings_factory`).
    with ExitStack() as stack:
        postgres = stack.enter_context(
            PostgresContainer(
                compose_image("postgres"),
                username="voicepilot",
                password="pg-fake-secret-for-tests",
                dbname="voicepilot",
                driver=None,
            )
        )
        redis = stack.enter_context(
            RedisContainer(compose_image("redis"), password="redis-fake-secret-for-tests")
        )
        qdrant = stack.enter_context(
            QdrantContainer(compose_image("qdrant"), api_key="qdrant-fake-secret-for-tests")
        )
        yield Dependencies(postgres=postgres, redis=redis, qdrant=qdrant)


def test_images_come_from_the_compose_file() -> None:
    assert compose_image("postgres").startswith("postgres:18.")
    assert compose_image("qdrant").endswith("-unprivileged")


def test_wrong_credentials_make_readyz_fail(
    dependencies: Dependencies, settings_factory: SettingsFactory
) -> None:
    settings = settings_factory(
        **dependencies.connection_settings(),
        redis_password="wrong-password",
        qdrant_api_key="wrong-key",
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["checks"]["redis"] == "error"
    assert response.json()["checks"]["qdrant"] == "error"


def test_readyz_is_200_with_all_up_and_503_when_postgres_stops(
    dependencies: Dependencies, settings_factory: SettingsFactory
) -> None:
    settings = settings_factory(**dependencies.connection_settings())
    with TestClient(create_app(settings)) as client:
        up = client.get("/readyz")
        assert up.status_code == 200, up.text
        assert up.json() == {
            "status": "ready",
            "checks": {"postgres": "ok", "redis": "ok", "qdrant": "ok"},
        }

        # Stop (not remove) the Postgres container: the "database is down" scenario.
        dependencies.postgres.get_wrapped_container().stop(timeout=1)

        down = client.get("/readyz")
        assert down.status_code == 503
        assert down.json() == {
            "status": "not_ready",
            "checks": {"postgres": "error", "redis": "ok", "qdrant": "ok"},
        }
