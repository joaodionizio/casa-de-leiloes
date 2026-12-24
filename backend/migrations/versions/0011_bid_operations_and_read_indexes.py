"""Persist optional bid identities and index measured read paths.

Revision ID: 0011
Revises: 0010
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bid_operations",
        sa.Column("lot_id", sa.Uuid(), nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("key", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("anti_sniping_applied", sa.Boolean(), nullable=False),
        sa.Column("total_cents", sa.BigInteger(), nullable=False),
        sa.Column("committed_cents", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("lot_id", "user_id", "key"),
        sa.ForeignKeyConstraint(
            ["lot_id", "sequence"],
            ["bids.lot_id", "bids.sequence"],
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "total_cents >= 0 AND total_cents <= 9007199254740991 "
            "AND committed_cents >= 0 AND committed_cents <= total_cents",
            name="wallet_range",
        ),
    )
    op.create_index("ix_bids_bidder_lot", "bids", ["bidder_id", "lot_id"])
    op.create_index(
        "ix_settlements_winner_lot",
        "lot_settlements",
        ["winner_user_id", "lot_id"],
        postgresql_where=sa.text("outcome = 'sold'"),
    )
    op.create_index(
        "ix_lots_pending_end",
        "lots",
        ["ends_at", "id"],
        postgresql_where=sa.text("cancelled_at IS NULL"),
    )


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(sa.text("SELECT EXISTS (SELECT 1 FROM bid_operations)"))
        .scalar_one()
    ):
        raise RuntimeError("Cannot downgrade with persisted bid operations")
    op.drop_index("ix_lots_pending_end", table_name="lots")
    op.drop_index("ix_bids_bidder_lot", table_name="bids")
    op.drop_index("ix_settlements_winner_lot", table_name="lot_settlements")
    op.drop_table("bid_operations")
