"""Logs are JSON, carry the request ID, and never contain secrets or error details."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

ClientFactory = Callable[..., TestClient]


def json_log_lines(output: str) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    for line in output.splitlines():
        line = line.strip()
        if line.startswith("{"):
            lines.append(json.loads(line))
    return lines


def test_each_request_writes_one_json_access_log_line(
    make_client: ClientFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    response = make_client().get("/healthz", headers={"X-Request-Id": "trace-me-1"})

    access_logs = [
        e for e in json_log_lines(capsys.readouterr().out) if e["event"] == "http_request"
    ]
    assert len(access_logs) == 1
    entry = access_logs[0]
    assert entry["request_id"] == response.headers["X-Request-Id"] == "trace-me-1"
    assert entry["method"] == "GET"
    assert entry["route"] == "/healthz"
    assert entry["status"] == 200
    assert entry["level"] == "info"
    assert "timestamp" in entry
    assert isinstance(entry["duration_ms"], float)


def test_readiness_failures_log_only_the_error_type(
    make_client: ClientFactory, capsys: pytest.CaptureFixture[str], fake_secrets: dict[str, str]
) -> None:
    leaked_detail = f"could not connect with password={fake_secrets['postgres_password']}"

    async def failing_check() -> None:
        raise ConnectionError(leaked_detail)

    make_client(checks={"postgres": failing_check}).get("/readyz")

    output = capsys.readouterr().out
    failures = [e for e in json_log_lines(output) if e["event"] == "readiness_check_failed"]
    assert failures == [
        {
            "event": "readiness_check_failed",
            "dependency": "postgres",
            "error_type": "ConnectionError",
            "level": "warning",
            "request_id": failures[0]["request_id"],
            "timestamp": failures[0]["timestamp"],
        }
    ]
    assert leaked_detail not in output


def test_no_secret_value_ever_appears_in_logs(
    make_client: ClientFactory, capsys: pytest.CaptureFixture[str], fake_secrets: dict[str, str]
) -> None:
    client = make_client()
    for path in ("/healthz", "/readyz", "/metrics", "/does-not-exist"):
        client.get(path)

    output = capsys.readouterr().out
    assert json_log_lines(output), "expected some log output"
    for secret in fake_secrets.values():
        assert secret not in output
