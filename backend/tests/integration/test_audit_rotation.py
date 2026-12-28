"""Rotation uses only generated test keys and the disposable PostgreSQL database."""

from datetime import timedelta

import pytest
from alembic import command
from sqlalchemy import text

from app.bid_reads import read_my_bids
from app.bids import IntegrityConflict, PlacedBid, place_bid
from app.config import IntegrityConfig
from app.lot_audit import read_audit
from app.lot_settlement import settle_lot
from tests.auth_support import BIDDER_EMAIL, OTHER_BIDDER_EMAIL, seeded_id
from tests.bid_support import bid_rows, live_lot, lot_state
from tests.db_guard import alembic_config
from tests.lot_support import db_now, integrity_secrets
from tests.wallet_support import seed_users_with_wallets, set_wallet


@pytest.fixture
def rotation(db_session_factory, clean_users):
    factory = db_session_factory
    seed_users_with_wallets(factory)
    alice, bob = seeded_id(BIDDER_EMAIL), seeded_id(OTHER_BIDDER_EMAIL)
    for user in (alice, bob):
        set_wallet(factory, user, 100_000)
    # Fixed synthetic keys never leave this test.
    audit, pseudonym = integrity_secrets()
    old = IntegrityConfig(audit, pseudonym)
    new = IntegrityConfig(
        audit,
        pseudonym,
        (("next", b"b" * 32),),
        (("next", b"q" * 32),),
        "next",
        "next",
    )
    return factory, alice, bob, old, new


def place(factory, lot, user, amount, config):
    with factory.begin() as session:
        return place_bid(
            session, lot_id=lot, bidder_id=user, amount_cents=amount, integrity=config
        )


def test_active_lot_rotates_and_settles_with_original_receipts(rotation):
    factory, alice, bob, old, new = rotation
    lot = live_lot(factory, starting_bid_cents=10000, min_increment_cents=1000)
    assert isinstance(place(factory, lot, alice, 10000, old), PlacedBid)
    original_alias = bid_rows(factory, lot)[0]["bidder_alias"]
    assert isinstance(place(factory, lot, bob, 11000, new), PlacedBid)
    assert isinstance(place(factory, lot, alice, 12000, new), PlacedBid)
    rows = bid_rows(factory, lot)
    assert [r["audit_key_id"] for r in rows] == ["legacy", "next", "next"]
    assert rows[2]["bidder_alias"] == original_alias
    assert lot_state(factory, lot)["anchor_key_id"] == "next"
    with factory() as session:
        assert read_audit(session, lot, new).integrity == "verified"
        mine = read_my_bids(session, lot_id=lot, user_id=alice, integrity=new)
        assert mine.my_bid_count == 2 and mine.bidder_alias == original_alias
    missing = IntegrityConfig(
        b"x" * 32,
        new.pseudonym_secret,
        (("next", b"b" * 32),),
        (("next", b"q" * 32),),
        "next",
        "next",
    )
    assert isinstance(place(factory, lot, bob, 13000, missing), IntegrityConflict)
    with factory.begin() as session:
        session.execute(
            text("UPDATE lots SET ends_at=:end WHERE id=:id"),
            {"end": db_now(factory) - timedelta(seconds=1), "id": lot},
        )
    first = settle_lot(factory, lot_id=lot, integrity=new)
    assert first.status == "settled_sold"
    second = settle_lot(factory, lot_id=lot, integrity=new)
    assert second.status == "already_settled" and second.receipt == first.receipt
    with factory() as session:
        assert read_audit(session, lot, new).integrity == "verified"


def test_unknown_key_id_and_downgrade_fail_closed(rotation, test_database_url):
    factory, alice, bob, old, new = rotation
    lot = live_lot(factory, starting_bid_cents=10000)
    assert isinstance(place(factory, lot, alice, 10000, new), PlacedBid)
    with pytest.raises(RuntimeError, match="non-legacy"):
        command.downgrade(alembic_config(test_database_url), "0009")
    with factory.begin() as session:
        session.execute(
            text("UPDATE bids SET audit_key_id='unknown' WHERE lot_id=:id"), {"id": lot}
        )
    assert isinstance(place(factory, lot, bob, 11000, new), IntegrityConflict)


def test_settled_legacy_receipt_remains_verifiable_after_rotation(rotation):
    factory, alice, _, old, new = rotation
    lot = live_lot(factory, starting_bid_cents=10000)
    assert isinstance(place(factory, lot, alice, 10000, old), PlacedBid)
    with factory.begin() as session:
        session.execute(
            text("UPDATE lots SET ends_at=:end WHERE id=:id"),
            {"end": db_now(factory) - timedelta(seconds=1), "id": lot},
        )
    original = settle_lot(factory, lot_id=lot, integrity=old)
    repeated = settle_lot(factory, lot_id=lot, integrity=new)
    assert original.status == "settled_sold"
    assert repeated.status == "already_settled" and repeated.receipt == original.receipt
    with factory() as session:
        assert read_audit(session, lot, new).integrity == "verified"
