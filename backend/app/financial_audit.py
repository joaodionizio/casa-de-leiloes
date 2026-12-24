"""Local, read-only financial diagnostics. Run with python -m app.financial_audit."""

import argparse
import ipaddress
import os

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.bids import IntegrityConflict, authenticate_previous_state, read_history
from app.lots import Lot

# Expired lots still reserve funds until settlement commits. Cancelled and
# settled lots release the reservation even though their bid history remains.
CHECKS = {
    "wallet_reservations": """
        SELECT w.user_id FROM wallets w
        LEFT JOIN (
          SELECT l.current_leader_id AS user_id, sum(l.current_bid_cents) AS reserved
          FROM lots l LEFT JOIN lot_settlements s ON s.lot_id = l.id
          WHERE l.cancelled_at IS NULL AND s.id IS NULL
            AND l.current_leader_id IS NOT NULL
          GROUP BY l.current_leader_id
        ) r ON r.user_id = w.user_id
        WHERE w.committed_balance_cents <> coalesce(r.reserved, 0)
    """,
    "missing_reserved_wallet": """
        SELECT l.id FROM lots l LEFT JOIN wallets w ON w.user_id = l.current_leader_id
        LEFT JOIN lot_settlements s ON s.lot_id = l.id
        WHERE l.cancelled_at IS NULL AND s.id IS NULL
          AND l.current_leader_id IS NOT NULL AND w.user_id IS NULL
    """,
    "lot_bid_summary": """
        SELECT l.id FROM lots l
        LEFT JOIN LATERAL (
          SELECT count(*) AS n, max(sequence) AS max_seq FROM bids WHERE lot_id = l.id
        ) c ON true
        LEFT JOIN bids b ON b.lot_id = l.id AND b.sequence = c.max_seq
        WHERE l.bid_count <> c.n OR coalesce(c.max_seq, 0) <> c.n
          OR l.current_bid_cents IS DISTINCT FROM b.amount_cents
          OR l.current_leader_id IS DISTINCT FROM b.bidder_id
          OR (b.sequence IS NOT NULL AND l.final_hash <> b.current_hash)
    """,
    "settlement_structure": """
        SELECT s.lot_id FROM lot_settlements s JOIN lots l ON l.id = s.lot_id
        LEFT JOIN bids b ON b.lot_id = s.lot_id AND b.sequence = s.winning_bid_sequence
        WHERE l.cancelled_at IS NOT NULL OR s.settled_at < l.ends_at
          OR s.bid_count <> l.bid_count OR s.final_hash <> l.final_hash
          OR s.anchor_hmac IS DISTINCT FROM l.anchor_hmac
          OR s.winner_user_id IS DISTINCT FROM l.current_leader_id
          OR s.final_amount_cents IS DISTINCT FROM l.current_bid_cents
          OR (s.outcome = 'sold' AND
              (b.bidder_id IS DISTINCT FROM s.winner_user_id
               OR b.bidder_alias IS DISTINCT FROM s.winner_alias
               OR b.amount_cents IS DISTINCT FROM s.final_amount_cents
               OR s.winner_user_id = l.auctioneer_id))
    """,
    "receipt_structure": """
        SELECT s.lot_id FROM lot_settlements s
        LEFT JOIN receipts r ON r.settlement_id = s.id
        WHERE (s.outcome = 'sold' AND
               (r.id IS NULL OR r.lot_id <> s.lot_id
                OR r.winning_bid_sequence <> s.winning_bid_sequence
                OR r.winner_alias <> s.winner_alias
                OR r.final_amount_cents <> s.final_amount_cents
                OR r.bid_count <> s.bid_count OR r.final_hash <> s.final_hash
                OR r.settled_at <> s.settled_at))
           OR (s.outcome = 'unsold' AND r.id IS NOT NULL)
    """,
    "incomplete_deposit": """
        SELECT user_id FROM deposit_operations
        WHERE total_cents IS NULL OR committed_cents IS NULL
    """,
    "bid_operation_owner": """
        SELECT o.lot_id FROM bid_operations o
        JOIN bids b ON b.lot_id = o.lot_id AND b.sequence = o.sequence
        WHERE b.bidder_id <> o.user_id
    """,
}

# These are observed flows only. Legacy deposits, initial balances and seed
# adjustments were never recorded as operations, so a delta is not proof of loss.
OBSERVED_BALANCES = """
    WITH flows AS (
      SELECT user_id, sum(amount_cents)::numeric AS cents
      FROM deposit_operations WHERE total_cents IS NOT NULL GROUP BY user_id
      UNION ALL
      SELECT winner_user_id, -sum(final_amount_cents)::numeric
      FROM lot_settlements WHERE outcome = 'sold' GROUP BY winner_user_id
      UNION ALL
      SELECT l.auctioneer_id, sum(s.final_amount_cents)::numeric
      FROM lot_settlements s JOIN lots l ON l.id = s.lot_id
      WHERE s.outcome = 'sold' GROUP BY l.auctioneer_id
    ), totals AS (
      SELECT user_id, sum(cents) AS cents FROM flows GROUP BY user_id
    )
    SELECT w.user_id, w.total_balance_cents - coalesce(t.cents, 0) AS delta
    FROM wallets w LEFT JOIN totals t ON t.user_id = w.user_id
    WHERE w.total_balance_cents <> coalesce(t.cents, 0)
"""


def local_url(raw: str) -> str:
    if any(key.startswith("PG") for key in os.environ):
        raise ValueError("Remove inherited PG environment variables")
    url = make_url(raw)
    if (
        url.drivername not in ("postgresql", "postgresql+psycopg")
        or not url.host
        or not ipaddress.ip_address(url.host).is_loopback
        or url.query
        or not url.database
        or not url.username
        or not url.password
    ):
        raise ValueError("An explicit loopback PostgreSQL URL is required")
    return url.set(drivername="postgresql+psycopg").render_as_string(
        hide_password=False
    )


def audit(session: Session, integrity=None) -> dict:
    report = {}
    for name, query in CHECKS.items():
        count = session.execute(
            text(f"SELECT count(*) FROM ({query}) AS issues")
        ).scalar_one()
        samples = (
            session.execute(text(f"SELECT * FROM ({query}) AS issues LIMIT 10"))
            .scalars()
            .all()
        )
        report[name] = {"count": count, "sample_ids": [str(value) for value in samples]}
    report["deposit_coverage"] = {
        "confirmed_keyed_count": session.execute(
            text(
                "SELECT count(*) FROM deposit_operations WHERE total_cents IS NOT NULL"
            )
        ).scalar_one(),
        "limitation": "Unkeyed deposits and opening balances cannot be reconstructed.",
    }
    delta_count = session.execute(
        text(f"SELECT count(*) FROM ({OBSERVED_BALANCES}) AS deltas")
    ).scalar_one()
    deltas = session.execute(
        text(f"SELECT * FROM ({OBSERVED_BALANCES}) AS deltas LIMIT 10")
    ).all()
    report["observed_balance_deltas"] = {
        "differing_wallets": delta_count,
        "samples": [
            {"user_id": str(row.user_id), "delta_cents": int(row.delta)}
            for row in deltas
        ],
        "limitation": (
            "Differences may be opening balances or unrecorded legacy deposits."
        ),
    }
    if integrity is not None:
        failures, legacy, checked = [], 0, 0
        last = None
        while True:
            stmt = select(Lot).order_by(Lot.id).limit(100)
            if last is not None:
                stmt = stmt.where(Lot.id > last)
            lots = session.scalars(stmt).all()
            if not lots:
                break
            for lot in lots:
                checked += 1
                if lot.anchor_hmac is None:
                    legacy += 1
                    continue
                result = authenticate_previous_state(
                    lot,
                    read_history(session, lot.id),
                    integrity=integrity,
                    lot_id=lot.id,
                )
                if isinstance(result, IntegrityConflict):
                    failures.append(str(lot.id))
            last = lots[-1].id
        report["crypto"] = {
            "count": len(failures),
            "sample_ids": failures[:10],
            "checked": checked,
            "legacy_without_anchor": legacy,
        }
    return report


def main() -> int:
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-crypto", action="store_true")
    args = parser.parse_args()
    try:
        url = local_url(os.environ["ATRIO_DIAGNOSTIC_DATABASE_URL"])
    except (KeyError, ValueError, TypeError):
        parser.error("Set ATRIO_DIAGNOSTIC_DATABASE_URL to an explicit loopback URL")
    integrity = None
    if args.verify_crypto:
        from app.config import (
            get_auth_settings,
            get_integrity_settings,
            integrity_config,
        )

        integrity = integrity_config(
            get_integrity_settings(), get_auth_settings().jwt_secret
        )
    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.connect().execution_options(
            isolation_level="REPEATABLE READ"
        ) as conn:
            with conn.begin():
                conn.execute(text("SET TRANSACTION READ ONLY"))
                with Session(bind=conn) as session:
                    report = audit(session, integrity)
        print(json.dumps(report, indent=2))
        return int(any(item.get("count", 0) for item in report.values()))
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
