"""Guarded migration rollback preserves persisted financial evidence."""

import uuid

import pytest
from alembic import command
from sqlalchemy import inspect, text

from tests.auth_support import BIDDER_EMAIL, seeded_id
from tests.bid_support import live_lot, run_bid
from tests.db_guard import alembic_config
from tests.wallet_support import seed_users_with_wallets, set_wallet


def test_financial_migration_round_trip(test_database_url, db_engine, clean_users):
    config = alembic_config(test_database_url)
    try:
        command.downgrade(config, "0008")
        assert "deposit_operations" not in inspect(db_engine).get_table_names()
    finally:
        command.upgrade(config, "head")
    assert "deposit_operations" in inspect(db_engine).get_table_names()


def test_downgrade_refuses_persisted_deposit(
    test_database_url, db_engine, clean_users, db_session_factory
):
    seed_users_with_wallets(db_session_factory)
    with db_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO deposit_operations "
                "(user_id, key, amount_cents, total_cents, committed_cents) "
                "VALUES (:user, :key, 100, 100, 0)"
            ),
            {"user": seeded_id(BIDDER_EMAIL), "key": uuid.uuid4()},
        )
    with pytest.raises(RuntimeError, match="persisted deposit"):
        command.downgrade(alembic_config(test_database_url), "0008")
    with db_engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM deposit_operations")) == 1


def test_downgrade_refuses_v2_history(
    test_database_url, db_engine, clean_users, db_session_factory
):
    seed_users_with_wallets(db_session_factory)
    set_wallet(db_session_factory, seeded_id(BIDDER_EMAIL), 1_000_000)
    lot = live_lot(db_session_factory)
    run_bid(db_session_factory, lot, seeded_id(BIDDER_EMAIL), 10000)
    with pytest.raises(RuntimeError, match="v2 bid history"):
        command.downgrade(alembic_config(test_database_url), "0008")
    with db_engine.connect() as connection:
        assert (
            connection.scalar(
                text("SELECT count(*) FROM bids WHERE canonical_version = 2")
            )
            == 1
        )
