"""Bounded HTTP and external response bodies."""

import httpx
import pytest

from app.artic import MAX_JSON_BYTES, ArticClient, CatalogUnavailable
from app.body_limit import MAX_BODY_BYTES
from tests.auth_support import HTTPS_ORIGIN, build_client


@pytest.mark.parametrize("chunked", [False, True])
def test_oversized_body_is_rejected_before_parsing(monkeypatch, chunked):
    client = build_client(monkeypatch, HTTPS_ORIGIN)
    body = b"x" * (MAX_BODY_BYTES + 1)
    content = iter([body[:100], body[100:]]) if chunked else body
    response = client.post(
        "/api/auth/login",
        content=content,
        headers={"Origin": HTTPS_ORIGIN, "Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["code"] == "payload_too_large"


def test_external_json_is_bounded_even_without_content_length():
    class Chunks(httpx.SyncByteStream):
        def __iter__(self):
            yield b"x" * (MAX_JSON_BYTES // 2)
            yield b"x" * (MAX_JSON_BYTES // 2 + 1)

    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, stream=Chunks()
        )
    )
    with pytest.raises(CatalogUnavailable, match="bad_shape"):
        ArticClient(transport=transport).search("art")


def test_seed_cli_requires_explicit_opt_in():
    import os
    from unittest.mock import patch

    from app.seed import main

    with patch.dict(os.environ, {"ENABLE_DEMO_SEED": "0"}):
        with pytest.raises(SystemExit, match="ENABLE_DEMO_SEED"):
            main()
