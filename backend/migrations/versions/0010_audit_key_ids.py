"""Identify audit keys for new signatures without rewriting history.

Revision ID: 0010
Revises: 0009
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for table, column in (("bids", "audit_key_id"), ("lots", "anchor_key_id")):
        op.add_column(table, sa.Column(column, sa.String(32), nullable=True))
        op.create_check_constraint(
            op.f(f"ck_{table}_{column}_format"),
            table,
            f"{column} IS NULL OR {column} ~ '^[a-z][a-z0-9_-]{{0,31}}$'",
        )


def downgrade() -> None:
    connection = op.get_bind()
    for table, column in (("bids", "audit_key_id"), ("lots", "anchor_key_id")):
        if connection.execute(
            sa.text(
                f"SELECT EXISTS (SELECT 1 FROM {table} WHERE {column} IS NOT NULL "
                f"AND {column} <> 'legacy')"  # noqa: S608
            )
        ).scalar_one():
            raise RuntimeError("Cannot downgrade with non-legacy audit key identifiers")
    for table, column in (("bids", "audit_key_id"), ("lots", "anchor_key_id")):
        op.drop_constraint(op.f(f"ck_{table}_{column}_format"), table, type_="check")
        op.drop_column(table, column)
