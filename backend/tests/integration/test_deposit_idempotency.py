"""Real PostgreSQL deposit retries, isolation and rollback."""

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select

from app import deposit_operations
from app.deposit_operations import DepositOperation
from tests.auth_support import (
    BIDDER_EMAIL,
    HTTPS_ORIGIN,
    OTHER_BIDDER_EMAIL,
    build_client,
    json_headers,
    login,
    seeded_id,
)
from tests.wallet_support import seed_users_with_wallets, wallet_row


@pytest.fixture
def seeded(db_session_factory, clean_users):
    seed_users_with_wallets(db_session_factory)
    return db_session_factory


def client_for(monkeypatch, seeded, email=BIDDER_EMAIL):
    client = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=seeded)
    assert login(client, HTTPS_ORIGIN, email).status_code == 200
    return client


def post(client, key, amount=1000):
    return client.post(
        "/api/wallet/deposit",
        json={"amount_cents": amount},
        headers={**json_headers(HTTPS_ORIGIN), "Idempotency-Key": str(key)},
    )


def test_replay_conflict_isolation_and_restart(monkeypatch, seeded):
    key = uuid.uuid4()
    alice = client_for(monkeypatch, seeded)
    first = post(alice, key)
    assert first.status_code == 200
    restarted = client_for(monkeypatch, seeded)
    assert post(restarted, key).json() == first.json()
    assert post(restarted, key, 2000).status_code == 409
    bob = client_for(monkeypatch, seeded, OTHER_BIDDER_EMAIL)
    assert bob.get(f"/api/wallet/deposits/{key}").status_code == 404
    assert post(bob, key).status_code == 200
    assert post(alice, uuid.uuid4()).status_code == 200
    assert restarted.get(f"/api/wallet/deposits/{key}").json()["amount_cents"] == 1000
    assert wallet_row(seeded, seeded_id(BIDDER_EMAIL))[0] == 2000
    assert wallet_row(seeded, seeded_id(OTHER_BIDDER_EMAIL))[0] == 1000


def test_concurrent_same_key_commits_once(monkeypatch, seeded):
    client = client_for(monkeypatch, seeded)
    key = uuid.uuid4()
    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(lambda _: post(client, key), range(12)))
    assert all(r.status_code == 200 for r in responses)
    assert all(r.json() == responses[0].json() for r in responses)
    assert wallet_row(seeded, seeded_id(BIDDER_EMAIL))[0] == 1000
    with seeded() as session:
        assert len(session.scalars(select(DepositOperation)).all()) == 1


def test_failure_before_commit_rolls_back_key_and_wallet(monkeypatch, seeded):
    client = client_for(monkeypatch, seeded)
    key = uuid.uuid4()
    original = deposit_operations.deposit

    def fail(*args):
        original(*args)
        raise RuntimeError("injected before commit")

    monkeypatch.setattr(deposit_operations, "deposit", fail)
    with pytest.raises(RuntimeError):
        post(client, key)
    assert wallet_row(seeded, seeded_id(BIDDER_EMAIL))[0] == 0
    assert client.get(f"/api/wallet/deposits/{key}").status_code == 404
    monkeypatch.setattr(deposit_operations, "deposit", original)
    assert post(client, key).status_code == 200
    assert wallet_row(seeded, seeded_id(BIDDER_EMAIL))[0] == 1000


@pytest.mark.parametrize("key", ["", "x" * 100, "00000000-0000-0000-0000-000000000000"])
def test_invalid_key_is_rejected(monkeypatch, seeded, key):
    assert post(client_for(monkeypatch, seeded), key).status_code == 400
    assert wallet_row(seeded, seeded_id(BIDDER_EMAIL))[0] == 0
