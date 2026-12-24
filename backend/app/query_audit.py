"""EXPLAIN read models against the synthetic atrio_perf database only."""

import os
import uuid

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url

from app.bid_reads import my_bids_statement, public_room_statement
from app.bids import Bid
from app.financial_audit import local_url
from app.lot_queries import my_lots_statement, public_snapshot_statement
from app.lots import Lot
from app.my_wins import my_wins_statement
from app.settlement_scheduler import _pending


def main() -> None:
    url = local_url(os.environ["ATRIO_DIAGNOSTIC_DATABASE_URL"])
    if make_url(url).database != "atrio_perf":
        raise SystemExit("Query audit requires the synthetic atrio_perf database")
    engine = create_engine(url, hide_parameters=True)
    lot_id = uuid.UUID("70100f96-4efc-0509-049b-84a32e08308b")
    try:
        with engine.connect() as connection:
            if connection.scalar(text("SELECT current_database()")) != "atrio_perf":
                raise SystemExit("Wrong database")
            connection.execute(text("SET TRANSACTION READ ONLY"))
            owner = connection.scalar(select(Lot.auctioneer_id).where(Lot.id == lot_id))
            bidder, alias = connection.execute(
                select(Bid.bidder_id, Bid.bidder_alias)
                .where(Bid.lot_id == lot_id)
                .limit(1)
            ).one()
            statements = {
                "public_catalog": public_snapshot_statement(),
                "owner_lots": my_lots_statement(owner),
                "room": public_room_statement(lot_id),
                "participation": my_bids_statement(lot_id, alias),
                "my_wins": my_wins_statement(bidder),
                "pending": select(Lot.ends_at, Lot.id)
                .where(*_pending(text("now()")))
                .order_by(Lot.ends_at, Lot.id)
                .limit(100),
                "user_bid_lots": select(Bid.lot_id)
                .where(Bid.bidder_id == bidder)
                .distinct(),
            }
            for name, statement in statements.items():
                sql = str(
                    statement.compile(engine, compile_kwargs={"literal_binds": True})
                )
                print(f"\n--- {name} ---")
                for row in connection.exec_driver_sql(
                    "EXPLAIN (ANALYZE, BUFFERS) " + sql
                ):
                    print(row[0])
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
