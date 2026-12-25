import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.observability import ObservabilityMiddleware, operation, remote_parent


@pytest.mark.parametrize(
    "value",
    [
        b"00-" + b"0" * 32 + b"-" + b"1" * 16 + b"-01",
        b"00-" + b"1" * 32 + b"-" + b"0" * 16 + b"-01",
        b"00-invalid",
        b"00-" + b"A" * 32 + b"-" + b"1" * 16 + b"-01",
        b"\xff" * 55,
    ],
)
def test_invalid_trace_parent_is_ignored(value):
    assert remote_parent([(b"traceparent", value)]) is None


def test_duplicate_trace_parent_is_ignored():
    value = b"00-" + b"1" * 32 + b"-" + b"2" * 16 + b"-01"
    assert remote_parent([(b"traceparent", value)] * 2) is None


def test_request_and_child_span_correlate_without_private_data(caplog):
    app = FastAPI()
    app.add_middleware(ObservabilityMiddleware)

    @app.get("/items/{item}")
    def item(item: str):
        with operation("example.read"):
            return {"ok": True}

    parent = "00-" + "1" * 32 + "-" + "2" * 16 + "-01"
    with caplog.at_level(logging.INFO, logger="app.observability"):
        with TestClient(app) as client:
            response = client.get(
                "/items/private-value?secret=hidden",
                headers={
                    "traceparent": parent,
                    "authorization": "Bearer private-token",
                },
            )
    assert response.status_code == 200
    assert response.headers["traceparent"].startswith("00-" + "1" * 32 + "-")
    assert "span=example.read" in caplog.text
    assert "span=GET /items/{item}" in caplog.text
    assert "parent_id=" + "2" * 16 in caplog.text
    for secret in ("private-value", "hidden", "private-token"):
        assert secret not in caplog.text


def test_failed_operation_does_not_export_exception_message(caplog):
    with caplog.at_level(logging.INFO, logger="app.observability"):
        with pytest.raises(ValueError):
            with operation("example.failure"):
                raise ValueError("private failure")
    assert "status=ERROR" in caplog.text
    assert "private failure" not in caplog.text


def test_metrics_use_route_templates_and_duration_buckets(monkeypatch):
    import app.observability as observability

    local = observability.Telemetry()
    monkeypatch.setattr(observability, "telemetry", local)
    app = FastAPI()
    app.add_middleware(ObservabilityMiddleware)

    @app.get("/orders/{order}")
    def order(order: str):
        return {"ok": True}

    try:
        with TestClient(app) as client:
            assert client.get("/orders/private-id").status_code == 200
        data = local.reader.get_metrics_data()
        metrics = {
            metric.name: metric
            for resource in data.resource_metrics
            for scope in resource.scope_metrics
            for metric in scope.metrics
        }
        count = metrics["http.requests"].data.data_points[0]
        assert count.value == 1
        assert dict(count.attributes) == {
            "method": "GET",
            "route": "/orders/{order}",
            "status": "2xx",
        }
        duration = metrics["http.duration"].data.data_points[0]
        assert duration.count == 1
        assert duration.explicit_bounds[0] == 0.005
    finally:
        local.meters.shutdown()
