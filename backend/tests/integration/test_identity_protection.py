"""Persistent session lifecycle and shared PostgreSQL abuse limits."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import jwt
import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app import rate_limit
from app.sessions import AuthSession
from tests.auth_support import (
    BIDDER_EMAIL,
    HTTPS_ORIGIN,
    build_client,
    cookie_name_of,
    json_headers,
    login,
    replace_test_cookie,
    secret_of,
    seed_demo_users,
)


@pytest.fixture
def seeded(db_session_factory: sessionmaker[Session], clean_users: None):
    seed_demo_users(db_session_factory)
    return db_session_factory


def test_logout_revokes_only_presented_session_across_app_restarts(monkeypatch, seeded):
    first = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=seeded)
    second = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=seeded)
    assert login(first, HTTPS_ORIGIN, BIDDER_EMAIL).status_code == 200
    assert login(second, HTTPS_ORIGIN, BIDDER_EMAIL).status_code == 200
    name = cookie_name_of(first)
    copied = first.cookies.get(name)
    other = second.cookies.get(name)
    assert copied != other
    assert (
        first.post("/api/auth/logout", headers=json_headers(HTTPS_ORIGIN)).status_code
        == 204
    )
    restarted = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=seeded)
    replace_test_cookie(restarted, name, copied)
    assert restarted.get("/api/me").status_code == 401
    assert second.get("/api/me").status_code == 200
    with seeded() as session:
        rows = session.scalars(select(AuthSession)).all()
        assert len(rows) == 2
        assert sum(row.revoked_at is not None for row in rows) == 1


def test_database_expiry_and_legacy_tokens_are_rejected(monkeypatch, seeded):
    client = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=seeded)
    login(client, HTTPS_ORIGIN, BIDDER_EMAIL)
    name = cookie_name_of(client)
    token = client.cookies.get(name)
    claims = jwt.decode(token, secret_of(client), algorithms=["HS256"])
    with seeded() as session:
        session.execute(
            update(AuthSession).values(
                expires_at=func.clock_timestamp() - timedelta(seconds=1)
            )
        )
        session.commit()
    assert client.get("/api/me").status_code == 401
    claims.pop("jti")
    client.cookies.clear()
    replace_test_cookie(
        client, name, jwt.encode(claims, secret_of(client), algorithm="HS256")
    )
    assert client.get("/api/me").status_code == 401
    assert login(client, HTTPS_ORIGIN, BIDDER_EMAIL).status_code == 200
    with seeded() as session:
        assert len(session.scalars(select(AuthSession)).all()) == 1


@pytest.mark.rate_limits
def test_shared_budget_is_atomic_and_recovers_after_expiry(db_session_factory):
    scope = f"test-{uuid.uuid4()}"
    budget = rate_limit.Budget(scope, "peer", 4, 60)
    secret = "test-secret"

    def consume(_):
        with db_session_factory() as session:
            try:
                rate_limit.enforce(session, secret, [budget])
                return 200
            except HTTPException as exc:
                assert exc.status_code == 429
                assert int(exc.headers["Retry-After"]) > 0
                return 429

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(consume, range(12)))
    assert results.count(200) == 4
    assert results.count(429) == 8
    with db_session_factory() as session:
        session.execute(
            update(rate_limit.RequestLimit)
            .where(rate_limit.RequestLimit.key == rate_limit._key(secret, budget))
            .values(
                window_start=0, expires_at=func.clock_timestamp() - timedelta(seconds=1)
            )
        )
        session.commit()
    assert consume(None) == 200


@pytest.mark.rate_limits
def test_login_budget_ignores_spoofed_forwarded_for(monkeypatch, seeded):
    client = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=seeded)
    # Each forged header must consume the same peer/account budget.
    for i in range(8):
        response = client.post(
            "/api/auth/login",
            json={"email": "absent@example.com", "password": "wrong"},
            headers={"Origin": HTTPS_ORIGIN, "X-Forwarded-For": f"192.0.2.{i}"},
        )
        assert response.status_code == 401
    blocked = client.post(
        "/api/auth/login",
        json={"email": "absent@example.com", "password": "wrong"},
        headers={"Origin": HTTPS_ORIGIN, "X-Forwarded-For": "198.51.100.1"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    assert blocked.json()["code"] == "rate_limited"
    assert login(client, HTTPS_ORIGIN, BIDDER_EMAIL).status_code == 200
