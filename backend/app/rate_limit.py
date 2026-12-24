"""PostgreSQL fixed-window limits shared by application processes."""

import hashlib
import hmac
import math
import secrets
from dataclasses import dataclass
from datetime import datetime

from fastapi import HTTPException, Request
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    case,
    delete,
    func,
    select,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db import Base


class RequestLimit(Base):
    __tablename__ = "request_limits"
    __table_args__ = (
        CheckConstraint("hits > 0", name="positive_hits"),
        Index("ix_request_limits_expiry", "expires_at"),
    )

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_start: Mapped[int] = mapped_column(BigInteger)
    hits: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


@dataclass(frozen=True)
class Budget:
    scope: str
    identity: str
    limit: int
    seconds: int


def _key(secret: str, budget: Budget) -> str:
    value = f"atrio-rate-v1:{budget.scope}:{budget.identity}".encode()
    return hmac.new(secret.encode(), value, hashlib.sha256).hexdigest()


def origin_identity(request: Request) -> str:
    # The ASGI peer is authoritative. Forwarded headers are deliberately ignored.
    return request.client.host if request.client else "unknown"


def enforce(session: Session, secret: str, budgets: list[Budget]) -> None:
    """Consume budgets in a consistent order and commit before expensive work."""
    try:
        epoch = session.scalar(select(func.extract("epoch", func.clock_timestamp())))
        assert epoch is not None
        now = int(epoch)
        if secrets.randbelow(100) == 0:
            expired = (
                select(RequestLimit.key)
                .where(RequestLimit.expires_at <= func.clock_timestamp())
                .order_by(RequestLimit.expires_at)
                .limit(200)
                .with_for_update(skip_locked=True)
            )
            session.execute(delete(RequestLimit).where(RequestLimit.key.in_(expired)))
        # Callers put shared budgets first, then origin, then account.
        for budget in budgets:
            start = now - now % budget.seconds
            statement = insert(RequestLimit).values(
                key=_key(secret, budget),
                window_start=start,
                hits=1,
                expires_at=func.to_timestamp(start + budget.seconds),
            )
            incoming = statement.excluded
            same_window = RequestLimit.window_start == incoming.window_start
            statement = statement.on_conflict_do_update(
                index_elements=[RequestLimit.key],
                set_={
                    "window_start": incoming.window_start,
                    "expires_at": incoming.expires_at,
                    "hits": case((same_window, RequestLimit.hits + 1), else_=1),
                },
                where=(RequestLimit.window_start < incoming.window_start)
                | (same_window & (RequestLimit.hits < budget.limit)),
            ).returning(RequestLimit.hits)
            if session.scalar(statement) is None:
                session.rollback()
                raise HTTPException(
                    429,
                    headers={
                        "Retry-After": str(
                            max(1, math.ceil(start + budget.seconds - now))
                        ),
                        "Cache-Control": "no-store",
                    },
                )
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise HTTPException(503, headers={"Cache-Control": "no-store"}) from None


def auth_limits(
    request: Request, session: Session, email: str, *, register: bool
) -> None:
    secret = request.app.state.session_config.jwt_secret.get_secret_value()
    action = "register" if register else "login"
    origin = origin_identity(request)
    enforce(
        session,
        secret,
        [
            Budget(f"{action}:global", "all", 200 if register else 600, 60),
            Budget(
                f"{action}:origin",
                origin,
                10 if register else 30,
                600 if register else 300,
            ),
            Budget(
                f"{action}:account-origin",
                f"{origin}:{email}",
                5 if register else 8,
                600 if register else 300,
            ),
        ],
    )


def catalog_limits(request: Request, session: Session) -> None:
    secret = request.app.state.session_config.jwt_secret.get_secret_value()
    origin = origin_identity(request)
    image = request.url.path.startswith("/api/catalog/images/")
    action = "image" if image else "catalog"
    enforce(
        session,
        secret,
        [
            Budget(f"{action}:global", "all", 1200 if image else 600, 60),
            Budget(f"{action}:origin", origin, 180 if image else 60, 60),
        ],
    )


def sensitive_limits(
    request: Request, session: Session, user_id: str, action: str, limit: int
) -> None:
    secret = request.app.state.session_config.jwt_secret.get_secret_value()
    enforce(session, secret, [Budget(f"{action}:user", user_id, limit, 60)])
