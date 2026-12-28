"""Optional durable identities for accepted bids. Caller owns the transaction."""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    select,
)
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.bids import (
    AcceptedBidResponse,
    Bid,
    BidLotStateResponse,
    PlaceBidResponse,
    PlacedBid,
    place_bid,
    place_bid_response,
)
from app.config import IntegrityConfig
from app.db import Base
from app.lots import lock_lot
from app.money import MAX_CENTS
from app.observability import traced
from app.wallet import WalletResponse


class BidOperation(Base):
    __tablename__ = "bid_operations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["lot_id", "sequence"],
            ["bids.lot_id", "bids.sequence"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            f"total_cents >= 0 AND total_cents <= {MAX_CENTS} "
            "AND committed_cents >= 0 AND committed_cents <= total_cents",
            name="wallet_range",
        ),
    )

    lot_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )
    key: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    sequence: Mapped[int] = mapped_column(BigInteger)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    anti_sniping_applied: Mapped[bool] = mapped_column(Boolean)
    total_cents: Mapped[int] = mapped_column(BigInteger)
    committed_cents: Mapped[int] = mapped_column(BigInteger)


@dataclass(frozen=True)
class BidReplay:
    response: PlaceBidResponse
    transitioned: bool


class BidKeyConflict:
    pass


def read_bid_operation(
    session: Session, lot_id: uuid.UUID, user_id: uuid.UUID, key: uuid.UUID
) -> PlaceBidResponse | None:
    row = session.execute(
        select(BidOperation, Bid)
        .join(
            Bid,
            (Bid.lot_id == BidOperation.lot_id)
            & (Bid.sequence == BidOperation.sequence),
        )
        .where(
            BidOperation.lot_id == lot_id,
            BidOperation.user_id == user_id,
            BidOperation.key == key,
            Bid.bidder_id == user_id,
        )
    ).one_or_none()
    if row is None:
        return None
    operation, bid = row
    return PlaceBidResponse(
        bid=AcceptedBidResponse(
            sequence=bid.sequence,
            bidder_alias=bid.bidder_alias,
            amount_cents=bid.amount_cents,
            placed_at=bid.placed_at,
        ),
        lot=BidLotStateResponse(
            current_bid_cents=bid.amount_cents,
            ends_at=operation.ends_at,
            anti_sniping_applied=operation.anti_sniping_applied,
        ),
        wallet=WalletResponse(
            total_balance_cents=operation.total_cents,
            committed_balance_cents=operation.committed_cents,
            available_balance_cents=operation.total_cents - operation.committed_cents,
        ),
    )


@traced("bid.keyed")
def place_keyed_bid(
    session: Session,
    *,
    lot_id: uuid.UUID,
    user_id: uuid.UUID,
    key: uuid.UUID,
    amount_cents: int,
    integrity: IntegrityConfig,
):
    # All attempts for this lot serialize before reading the operation. No
    # operation row or wallet is locked before the lot.
    if lock_lot(session, lot_id) is None:
        return None
    previous = read_bid_operation(session, lot_id, user_id, key)
    if previous is not None:
        if previous.bid.amount_cents != amount_cents:
            return BidKeyConflict()
        return BidReplay(previous, False)
    outcome = place_bid(
        session,
        lot_id=lot_id,
        bidder_id=user_id,
        amount_cents=amount_cents,
        integrity=integrity,
    )
    if not isinstance(outcome, PlacedBid):
        return outcome
    session.add(
        BidOperation(
            lot_id=lot_id,
            user_id=user_id,
            key=key,
            sequence=outcome.sequence,
            ends_at=outcome.ends_at,
            anti_sniping_applied=outcome.anti_sniping_applied,
            total_cents=outcome.wallet.total_balance_cents,
            committed_cents=outcome.wallet.committed_balance_cents,
        )
    )
    session.flush()
    return BidReplay(place_bid_response(outcome), True)
