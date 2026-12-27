"""/metrics exposes Prometheus metrics labelled by route template, never raw paths."""

from collections.abc import Callable

from fastapi.testclient import TestClient

ClientFactory = Callable[..., TestClient]


def test_metrics_endpoint_uses_prometheus_text_format(make_client: ClientFactory) -> None:
    response = make_client().get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "vp_http_requests_total" in response.text
    assert "process_cpu_seconds_total" in response.text


def test_requests_are_counted_by_route_and_status(make_client: ClientFactory) -> None:
    client = make_client()
    client.get("/healthz")
    client.get("/healthz")

    text = client.get("/metrics").text

    assert 'vp_http_requests_total{method="GET",route="/healthz",status="200"} 2.0' in text
    assert 'vp_http_request_duration_seconds_count{method="GET",route="/healthz"} 2.0' in text


def test_unknown_paths_share_one_label_and_are_never_recorded(make_client: ClientFactory) -> None:
    client = make_client()
    client.get("/customers/03001234567/secret-path")

    text = client.get("/metrics").text

    assert 'route="unmatched",status="404"' in text
    assert "03001234567" not in text
    assert "secret-path" not in text
