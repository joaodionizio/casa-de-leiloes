"""Durable, per-user deposit idempotency. The caller owns the transaction."""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db import Base
from app.money import MAX_CENTS
from app.observability import traced
from app.wallet import DepositRefusal, Wallet, deposit


class DepositOperation(Base):
    __tablename__ = "deposit_operations"
    __table_args__ = (
        CheckConstraint(
            f"amount_cents > 0 AND amount_cents <= {MAX_CENTS}", name="amount_range"
        ),
        CheckConstraint(
            "(total_cents IS NULL AND committed_cents IS NULL) OR "
            "(total_cents IS NOT NULL AND committed_cents IS NOT NULL "
            f"AND total_cents <= {MAX_CENTS} AND committed_cents >= 0 "
            "AND total_cents >= committed_cents)",
            name="result_range",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )
    key: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    amount_cents: Mapped[int] = mapped_column(BigInteger)
    total_cents: Mapped[int | None] = mapped_column(BigInteger)
    committed_cents: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )


class DepositKeyConflict:
    pass


@traced("wallet.keyed_deposit")
def apply_keyed_deposit(
    session: Session, user_id: uuid.UUID, key: uuid.UUID, amount: int
) -> DepositOperation | DepositKeyConflict | DepositRefusal:
    # The unique index serializes identical keys before any wallet lock.
    inserted = session.scalar(
        insert(DepositOperation)
        .values(user_id=user_id, key=key, amount_cents=amount)
        .on_conflict_do_nothing(index_elements=["user_id", "key"])
        .returning(DepositOperation.key)
    )
    operation = session.get(DepositOperation, (user_id, key))
    if operation is None:
        raise RuntimeError("deposit operation missing")
    if inserted is None:
        if operation.amount_cents != amount:
            return DepositKeyConflict()
        if operation.total_cents is None or operation.committed_cents is None:
            raise RuntimeError("incomplete committed deposit")
        return operation
    result = deposit(session, user_id, amount)
    if isinstance(result, DepositRefusal):
        return result
    assert isinstance(result, Wallet)
    operation.total_cents = result.total_balance_cents
    operation.committed_cents = result.committed_balance_cents
    session.flush()
    return operation


def read_deposit(
    session: Session, user_id: uuid.UUID, key: uuid.UUID
) -> DepositOperation | None:
    return session.scalar(
        select(DepositOperation).where(
            DepositOperation.user_id == user_id, DepositOperation.key == key
        )
    )
