"""Server-side session records. Only random identifiers are persisted."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, delete, func, select, update
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db import Base


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (
        Index("ix_auth_sessions_expiry", "expires_at"),
        Index("ix_auth_sessions_user", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


def active_session(session: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    return (
        session.scalar(
            select(AuthSession.id).where(
                AuthSession.id == session_id,
                AuthSession.user_id == user_id,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > func.clock_timestamp(),
            )
        )
        is not None
    )


def revoke_session(session: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> None:
    session.execute(
        update(AuthSession)
        .where(
            AuthSession.id == session_id,
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=func.clock_timestamp())
    )


def prune_sessions(session: Session) -> None:
    expired = (
        select(AuthSession.id)
        .where(AuthSession.expires_at <= func.clock_timestamp())
        .order_by(AuthSession.expires_at)
        .limit(100)
        .with_for_update(skip_locked=True)
    )
    session.execute(delete(AuthSession).where(AuthSession.id.in_(expired)))
