"""Persistent deposit operations and support for bid canonical v2.

Revision ID: 0009
Revises: 0008
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "deposit_operations",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("key", sa.Uuid(), primary_key=True),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("total_cents", sa.BigInteger()),
        sa.Column("committed_cents", sa.BigInteger()),
        sa.CheckConstraint(
            "amount_cents > 0 AND amount_cents <= 9007199254740991", name="amount_range"
        ),
        sa.CheckConstraint(
            "(total_cents IS NULL AND committed_cents IS NULL) OR "
            "(total_cents IS NOT NULL AND committed_cents IS NOT NULL "
            "AND total_cents <= 9007199254740991 AND committed_cents >= 0 "
            "AND total_cents >= committed_cents)",
            name="result_range",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
    )
    op.drop_constraint(op.f("ck_bids_canonical_version"), "bids", type_="check")
    op.create_check_constraint(
        op.f("ck_bids_canonical_version"), "bids", "canonical_version IN (1, 2)"
    )


def downgrade() -> None:
    # Refuse to discard financial idempotency records or strand v2 history.
    connection = op.get_bind()
    if connection.execute(
        sa.text("SELECT EXISTS (SELECT 1 FROM deposit_operations)")
    ).scalar_one():
        raise RuntimeError("Cannot downgrade with persisted deposit operations")
    if connection.execute(
        sa.text("SELECT EXISTS (SELECT 1 FROM bids WHERE canonical_version <> 1)")
    ).scalar_one():
        raise RuntimeError("Cannot downgrade with v2 bid history")
    op.drop_constraint(op.f("ck_bids_canonical_version"), "bids", type_="check")
    op.create_check_constraint(
        op.f("ck_bids_canonical_version"), "bids", "canonical_version = 1"
    )
    op.drop_table("deposit_operations")
