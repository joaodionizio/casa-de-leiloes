"""Local synthetic benchmark of the full bid-chain verification path."""

import argparse
import json
import statistics
from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID

from app.bid_integrity import (
    GENESIS_HASH,
    CanonicalBid,
    VerifiableBid,
    compute_bid_hash,
    verify_bid_chain,
)

LOT = UUID("12345678-1234-5678-9abc-def012345678")


def make_chain(count: int) -> tuple[VerifiableBid, ...]:
    if count < 1:
        raise ValueError("count must be positive")
    previous = GENESIS_HASH
    records = []
    for sequence in range(1, count + 1):
        bid = CanonicalBid(
            v=1,
            lot_id=LOT,
            sequence=sequence,
            bidder_alias="Licitante-0123456789ABCDEF",
            amount_cents=1000 + sequence,
            timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            previous_hash=previous,
        )
        previous = compute_bid_hash(bid)
        records.append(VerifiableBid(bid=bid, current_hash=previous))
    return tuple(records)


def measure(count: int, repeats: int) -> dict:
    records = make_chain(count)
    timings = []
    for _ in range(repeats):
        start = perf_counter()
        if not verify_bid_chain(records, lot_id=LOT):
            raise RuntimeError("Synthetic chain verification failed")
        timings.append((perf_counter() - start) * 1000)
    broken = (*records[:-1], VerifiableBid(bid=records[-1].bid, current_hash="f" * 64))
    if verify_bid_chain(broken, lot_id=LOT):
        raise RuntimeError("Tampering was not detected")
    return {
        "bids": count,
        "repeats": repeats,
        "milliseconds": timings,
        "median_ms": statistics.median(timings),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[10, 100, 1000, 10000])
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.repeats < 1 or any(size < 1 for size in args.sizes):
        parser.error("sizes and repeats must be positive")
    print(json.dumps([measure(size, args.repeats) for size in args.sizes], indent=2))


if __name__ == "__main__":
    main()
