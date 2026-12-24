"""Compare the complete ORM registry with the migrated PostgreSQL schema."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import CheckConstraint, inspect

from app.schema import Base


def test_migrated_schema_matches_models(db_engine):
    with db_engine.connect() as connection:
        context = MigrationContext.configure(
            connection, opts={"compare_type": True, "compare_server_default": True}
        )
        assert compare_metadata(context, Base.metadata) == []
        inspector = inspect(connection)
        for name, table in Base.metadata.tables.items():
            expected = {
                c.name for c in table.constraints if isinstance(c, CheckConstraint)
            }
            actual = {c["name"] for c in inspector.get_check_constraints(name)}
            assert actual == expected, name
