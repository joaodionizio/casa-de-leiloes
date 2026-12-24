"""Exercise the additive migration only on the guarded disposable database."""

from alembic import command
from sqlalchemy import inspect

from tests.db_guard import alembic_config


def test_identity_migration_round_trip(test_database_url, db_engine, clean_users):
    config = alembic_config(test_database_url)
    try:
        command.downgrade(config, "0007")
        db_engine.dispose()
        assert "auth_sessions" not in inspect(db_engine).get_table_names()
        assert "request_limits" not in inspect(db_engine).get_table_names()
        assert "users" in inspect(db_engine).get_table_names()
    finally:
        command.upgrade(config, "head")
        db_engine.dispose()
    tables = set(inspect(db_engine).get_table_names())
    assert {"auth_sessions", "request_limits", "users"} <= tables
