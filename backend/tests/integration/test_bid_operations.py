"""Durable bid identities under real PostgreSQL transactions."""

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from sqlalchemy import func, select, text

from app.bid_operations import BidOperation
from app.financial_audit import audit
from tests.auth_support import (
    BIDDER_EMAIL,
    HTTPS_ORIGIN,
    OTHER_BIDDER_EMAIL,
    build_client,
    json_headers,
    login,
    seeded_id,
)
from tests.bid_support import integrity, live_lot
from tests.db_guard import alembic_config
from tests.wallet_support import seed_users_with_wallets, set_wallet, wallet_row


@pytest.fixture
def scenario(db_session_factory, clean_users):
    seed_users_with_wallets(db_session_factory)
    for email in (BIDDER_EMAIL, OTHER_BIDDER_EMAIL):
        set_wallet(db_session_factory, seeded_id(email), 100_000)
    return db_session_factory, live_lot(db_session_factory, starting_bid_cents=10_000)


def test_replay_after_cancel_and_account_isolation(monkeypatch, scenario):
    factory, lot = scenario
    client = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=factory)
    assert login(client, HTTPS_ORIGIN, BIDDER_EMAIL).status_code == 200
    key = uuid.uuid4()
    path = f"/api/lots/{lot}/bids"
    headers = {**json_headers(HTTPS_ORIGIN), "Idempotency-Key": str(key)}
    first = client.post(path, json={"amount_cents": 10_000}, headers=headers)
    assert first.status_code == 201
    with factory.begin() as session:
        session.execute(
            text("UPDATE lots SET cancelled_at=clock_timestamp() WHERE id=:id"),
            {"id": lot},
        )
    assert (
        client.post(path, json={"amount_cents": 10_000}, headers=headers).json()
        == first.json()
    )
    assert (
        client.post(path, json={"amount_cents": 11_000}, headers=headers).status_code
        == 409
    )
    assert client.get(f"{path}/operations/{key}").json() == first.json()
    other = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=factory)
    assert login(other, HTTPS_ORIGIN, OTHER_BIDDER_EMAIL).status_code == 200
    assert other.get(f"{path}/operations/{key}").status_code == 404
    assert (
        client.post(
            path,
            json={"amount_cents": 11_000},
            headers={**headers, "Idempotency-Key": "invalid"},
        ).status_code
        == 400
    )


def test_simultaneous_replays_and_read_only_audit(monkeypatch, scenario):
    factory, lot = scenario
    client = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=factory)
    assert login(client, HTTPS_ORIGIN, BIDDER_EMAIL).status_code == 200
    key = uuid.uuid4()
    headers = {**json_headers(HTTPS_ORIGIN), "Idempotency-Key": str(key)}

    def submit(_):
        return client.post(
            f"/api/lots/{lot}/bids", json={"amount_cents": 10_000}, headers=headers
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(submit, range(10)))
    assert all(r.status_code == 201 for r in responses)
    assert all(r.json() == responses[0].json() for r in responses)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(BidOperation)) == 1
        report = audit(session, integrity())
        assert all(item.get("count", 0) == 0 for item in report.values())
    assert wallet_row(factory, seeded_id(BIDDER_EMAIL)) == (100_000, 10_000)
    with factory.begin() as session:
        session.execute(
            text("UPDATE wallets SET committed_balance_cents=0 WHERE user_id=:id"),
            {"id": seeded_id(BIDDER_EMAIL)},
        )
    with factory() as session:
        assert audit(session)["wallet_reservations"]["count"] == 1


def test_new_key_after_outbid_and_downgrade_guard(
    monkeypatch, scenario, test_database_url
):
    factory, lot = scenario
    alice = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=factory)
    assert login(alice, HTTPS_ORIGIN, BIDDER_EMAIL).status_code == 200
    bob = build_client(monkeypatch, HTTPS_ORIGIN, session_factory=factory)
    assert login(bob, HTTPS_ORIGIN, OTHER_BIDDER_EMAIL).status_code == 200
    path = f"/api/lots/{lot}/bids"

    def post(client, amount, key):
        return client.post(
            path,
            json={"amount_cents": amount},
            headers={**json_headers(HTTPS_ORIGIN), "Idempotency-Key": str(key)},
        )

    first_key = uuid.uuid4()
    first = post(alice, 10_000, first_key)
    assert first.status_code == 201
    assert post(bob, 15_000, uuid.uuid4()).status_code == 201
    assert post(alice, 20_000, uuid.uuid4()).status_code == 201
    assert post(alice, 10_000, first_key).json() == first.json()
    with pytest.raises(RuntimeError, match="persisted bid operations"):
        command.downgrade(alembic_config(test_database_url), "0010")
    with factory() as session:
        assert all(
            item.get("count", 0) == 0 for item in audit(session, integrity()).values()
        )


def test_rollback_does_not_persist_operation_or_reservation(scenario):
    from app.bid_operations import place_keyed_bid, read_bid_operation

    factory, lot = scenario
    key, user = uuid.uuid4(), seeded_id(BIDDER_EMAIL)
    with factory() as session:
        result = place_keyed_bid(
            session,
            lot_id=lot,
            user_id=user,
            key=key,
            amount_cents=10_000,
            integrity=integrity(),
        )
        assert result.transitioned
        session.rollback()
        assert read_bid_operation(session, lot, user, key) is None
    assert wallet_row(factory, user) == (100_000, 0)
