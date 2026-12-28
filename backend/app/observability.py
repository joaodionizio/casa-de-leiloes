"""Local OpenTelemetry traces and bounded operational metrics.

Only names and attributes selected here are exported. No request bodies, URLs,
query strings, SQL, exception messages or financial identifiers are recorded.
"""

import functools
import logging
import re
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.metrics.view import ExplicitBucketHistogramAggregation, View
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import SpanContext, TraceFlags
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("app.observability")
TRACE_PARENT = re.compile(r"00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})")
METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})


def remote_parent(headers: list[tuple[bytes, bytes]]) -> trace.Span | None:
    values = [v for k, v in headers if k.lower() == b"traceparent"]
    if len(values) != 1 or len(values[0]) != 55:
        return None
    try:
        match = TRACE_PARENT.fullmatch(values[0].decode("ascii"))
    except UnicodeDecodeError:
        return None
    if not match:
        return None
    trace_id, span_id, flags = (int(part, 16) for part in match.groups())
    if not trace_id or not span_id:
        return None
    return trace.NonRecordingSpan(
        SpanContext(
            trace_id, span_id, is_remote=True, trace_flags=TraceFlags(flags & 1)
        )
    )


class SafeSpanExporter(SpanExporter):
    def export(self, spans):
        for span in spans:
            context = span.context
            if context is not None:
                logger.info(
                    "trace span=%s trace_id=%032x span_id=%016x parent_id=%016x "
                    "duration_ms=%.3f status=%s",
                    span.name,
                    context.trace_id,
                    context.span_id,
                    span.parent.span_id if span.parent else 0,
                    (span.end_time - span.start_time) / 1_000_000,
                    span.status.status_code.name,
                )
        return SpanExportResult.SUCCESS

    def shutdown(self):
        pass


class Telemetry:
    def __init__(self) -> None:
        resource = Resource({"service.name": "atrio"})
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(SimpleSpanProcessor(SafeSpanExporter()))
        self.tracer = provider.get_tracer("atrio")
        self.reader = InMemoryMetricReader()
        self.meters = MeterProvider(
            resource=resource,
            metric_readers=[self.reader],
            views=[
                View(
                    instrument_name="http.duration",
                    aggregation=ExplicitBucketHistogramAggregation(
                        boundaries=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5)
                    ),
                )
            ],
        )
        meter = self.meters.get_meter("atrio")
        self.requests = meter.create_counter("http.requests", unit="{request}")
        self.duration = meter.create_histogram("http.duration", unit="s")
        self.rooms = meter.create_up_down_counter(
            "websocket.connections", unit="{connection}"
        )
        self.cycles = meter.create_counter("settlement.cycles", unit="{cycle}")
        self._last_report = time.monotonic()
        self._lock = threading.Lock()

    def report_if_due(self) -> None:
        now = time.monotonic()
        with self._lock:
            if now - self._last_report < 60:
                return
            self._last_report = now
            data = self.reader.get_metrics_data()
        if data:
            # Labels are limited to route templates, method and status class.
            for resource in data.resource_metrics:
                for scope in resource.scope_metrics:
                    for metric in scope.metrics:
                        for point in metric.data.data_points:
                            logger.info(
                                "metric name=%s labels=%s value=%s count=%s sum=%s "
                                "buckets=%s",
                                metric.name,
                                dict(point.attributes),
                                getattr(point, "value", None),
                                getattr(point, "count", None),
                                getattr(point, "sum", None),
                                getattr(point, "bucket_counts", None),
                            )


telemetry = Telemetry()


@contextmanager
def operation(name: str):
    # Names must be static constants at call sites.
    with telemetry.tracer.start_as_current_span(
        name, record_exception=False, set_status_on_exception=False
    ) as span:
        try:
            yield span
        except Exception:
            span.set_status(trace.Status(trace.StatusCode.ERROR))
            raise


def traced(name: str) -> Callable:
    def decorate(function: Callable) -> Callable:
        @functools.wraps(function)
        def wrapped(*args, **kwargs):
            with operation(name):
                return function(*args, **kwargs)

        return wrapped

    return decorate


class ObservabilityMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        kind = scope["type"]
        if kind not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        parent = remote_parent(scope.get("headers", []))
        context = trace.set_span_in_context(parent) if parent else None
        status = 500
        started = time.monotonic()
        with telemetry.tracer.start_as_current_span(
            kind,
            context=context,
            kind=trace.SpanKind.SERVER,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:

            async def observe_send(message: Message) -> None:
                nonlocal status
                if message["type"] == "http.response.start":
                    status = message["status"]
                    ctx = span.get_span_context()
                    flags = int(ctx.trace_flags) & 1
                    value = f"00-{ctx.trace_id:032x}-{ctx.span_id:016x}-{flags:02x}"
                    message = {
                        **message,
                        "headers": [
                            (k, v)
                            for k, v in message.get("headers", [])
                            if k.lower() != b"traceparent"
                        ]
                        + [(b"traceparent", value.encode("ascii"))],
                    }
                await send(message)

            if kind == "websocket":
                telemetry.rooms.add(1)
            try:
                await self.app(scope, receive, observe_send)
            except Exception:
                span.set_status(trace.Status(trace.StatusCode.ERROR))
                raise
            finally:
                route = getattr(scope.get("route"), "path", "unmatched")
                method = scope.get("method", "OTHER")
                method = method if method in METHODS else "OTHER"
                span.update_name(f"{method} {route}" if kind == "http" else "websocket")
                if kind == "http":
                    span.set_attribute("http.request.method", method)
                    span.set_attribute("http.route", route)
                    span.set_attribute("http.response.status_code", status)
                    if status >= 500:
                        span.set_status(trace.Status(trace.StatusCode.ERROR))
                    labels = {
                        "method": method,
                        "route": route,
                        "status": str(status // 100) + "xx",
                    }
                    telemetry.requests.add(1, labels)
                    telemetry.duration.record(time.monotonic() - started, labels)
                else:
                    telemetry.rooms.add(-1)
                telemetry.report_if_due()
