"""Resolve persisted key identifiers without exposing key material."""

from app.bid_integrity import (
    CanonicalBid,
    canonical_from_row,
    generate_bidder_alias,
    verify_anchor_hmac,
)
from app.config import IntegrityConfig


def canonical_for_row(row, integrity: IntegrityConfig) -> CanonicalBid:
    key = integrity.audit_key(getattr(row, "audit_key_id", None))
    return canonical_from_row(row, audit_hmac_secret=key)


def verify_stored_anchor(state, signature, key_id, integrity: IntegrityConfig) -> bool:
    return verify_anchor_hmac(
        state, signature, audit_hmac_secret=integrity.audit_key(key_id)
    )


def matching_aliases(lot_id, user_id, integrity: IntegrityConfig) -> tuple[str, ...]:
    return tuple(
        generate_bidder_alias(
            lot_id=lot_id,
            user_id=user_id,
            pseudonym_secret=integrity.pseudonym_key(key_id),
        )
        for key_id in integrity.pseudonym_key_ids
    )


def active_alias(lot_id, user_id, integrity: IntegrityConfig) -> str:
    return generate_bidder_alias(
        lot_id=lot_id,
        user_id=user_id,
        pseudonym_secret=integrity.pseudonym_key(integrity.pseudonym_active_key_id),
    )
