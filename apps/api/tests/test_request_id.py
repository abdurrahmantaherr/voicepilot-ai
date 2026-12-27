"""Every response carries an X-Request-Id; unsafe incoming IDs are replaced."""

import re
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

ClientFactory = Callable[..., TestClient]


def test_generates_a_request_id_when_none_is_sent(make_client: ClientFactory) -> None:
    response = make_client().get("/healthz")

    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-Id"])


def test_echoes_a_valid_incoming_request_id(make_client: ClientFactory) -> None:
    response = make_client().get("/healthz", headers={"X-Request-Id": "abc-123_test.1"})

    assert response.headers["X-Request-Id"] == "abc-123_test.1"


@pytest.mark.parametrize(
    "unsafe_id",
    ["x" * 65, "has space", "line\nbreak", "<script>", ""],
)
def test_replaces_unsafe_incoming_request_ids(make_client: ClientFactory, unsafe_id: str) -> None:
    response = make_client().get("/healthz", headers={"X-Request-Id": unsafe_id})

    assert response.headers["X-Request-Id"] != unsafe_id
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-Id"])


def test_each_request_gets_its_own_id(make_client: ClientFactory) -> None:
    client = make_client()

    first = client.get("/healthz").headers["X-Request-Id"]
    second = client.get("/healthz").headers["X-Request-Id"]

    assert first != second
