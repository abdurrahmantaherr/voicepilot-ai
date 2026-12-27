"""Settings load from VP_* environment variables and never reveal secrets when printed."""

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from voicepilot_api.settings import Settings

SettingsFactory = Callable[..., Settings]


def test_secrets_are_masked_when_printed_or_serialised(
    settings_factory: SettingsFactory, fake_secrets: dict[str, str]
) -> None:
    settings = settings_factory()

    for text in (repr(settings), str(settings), settings.model_dump_json()):
        for secret in fake_secrets.values():
            assert secret not in text
    assert settings.postgres_password.get_secret_value() == fake_secrets["postgres_password"]


def test_defaults_match_the_local_compose_stack(settings_factory: SettingsFactory) -> None:
    settings = settings_factory()

    assert (settings.postgres_host, settings.postgres_port) == ("127.0.0.1", 5432)
    assert (settings.redis_host, settings.redis_port) == ("127.0.0.1", 6379)
    assert settings.qdrant_url == "http://127.0.0.1:6333"


def test_values_are_read_from_vp_prefixed_environment_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VP_POSTGRES_HOST", "db.internal")
    monkeypatch.setenv("VP_POSTGRES_PORT", "6543")
    monkeypatch.setenv("VP_POSTGRES_USER", "app")
    monkeypatch.setenv("VP_POSTGRES_PASSWORD", "from-env")
    monkeypatch.setenv("VP_POSTGRES_DB", "appdb")
    monkeypatch.setenv("VP_REDIS_PASSWORD", "from-env")
    monkeypatch.setenv("VP_QDRANT_API_KEY", "from-env")

    settings = Settings(_env_file=None)

    assert settings.postgres_host == "db.internal"
    assert settings.postgres_port == 6543


def test_missing_required_secret_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("VP_POSTGRES_USER", "VP_POSTGRES_PASSWORD", "VP_POSTGRES_DB"):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, redis_password="x", qdrant_api_key="x")
