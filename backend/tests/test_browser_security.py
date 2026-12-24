import base64
import hashlib
import logging
import re

import pytest
from fastapi.testclient import TestClient

from app.browser_security import browser_policy
from app.csrf import parse_origin
from app.main import create_app
from app.safe_logging import SafeLogFilter


@pytest.mark.parametrize(
    "origin,https",
    [
        ("https://casa.example", True),
        ("http://localhost:5173", False),
    ],
)
def test_browser_headers_and_cache(origin, https):
    client = TestClient(create_app(app_origin=origin))
    response = client.get("/api/me")
    assert response.status_code == 401
    headers = response.headers
    policy = headers["content-security-policy"]
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy
    assert "unsafe-inline" not in policy and "unsafe-eval" not in policy
    assert "img-src 'self'" in policy and "font-src 'self'" in policy
    assert ("wss://casa.example" if https else "ws://localhost:5173") in policy
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["cache-control"] == "no-store"
    assert ("strict-transport-security" in headers) is https
    assert "server" not in headers


def test_swagger_bootstrap_is_hashed_only_on_docs():
    response = TestClient(create_app(app_origin="https://casa.example")).get(
        "/api/docs"
    )
    scripts = re.findall(r"<script>(.*?)</script>", response.text, re.DOTALL)
    assert scripts
    for script in scripts:
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        assert f"'sha256-{digest}'" in response.headers["content-security-policy"]
    assert "cdn.jsdelivr.net" not in browser_policy("https://casa.example")


@pytest.mark.parametrize(
    "value", ["https://casa.exa\nmple", "https://casa.example\\@evil.test"]
)
def test_control_and_backslash_origins_rejected(value):
    assert parse_origin(value) is None


def test_log_filter_removes_exception_and_websocket_request_data():
    record = logging.LogRecord(
        "uvicorn.error",
        logging.ERROR,
        "",
        0,
        "failure %s",
        ("private",),
        (ValueError, ValueError("private"), None),
    )
    assert SafeLogFilter().filter(record)
    assert "private" not in record.getMessage()
    assert record.exc_info is None
    record = logging.LogRecord(
        "uvicorn.error",
        logging.INFO,
        "",
        0,
        '%s - "WebSocket %s" [accepted]',
        ("peer", "/ws?token=private"),
        None,
    )
    assert SafeLogFilter().filter(record)
    assert "private" not in record.getMessage()
