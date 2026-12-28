import pytest

from app.bid_integrity import verify_bid_chain
from scripts.benchmark_integrity import LOT, make_chain, measure


@pytest.mark.parametrize("count", [1, 100, 1000])
def test_synthetic_chain_and_tampering(count):
    records = make_chain(count)
    assert len(records) == count
    assert verify_bid_chain(records, lot_id=LOT)
    result = measure(count, 1)
    assert result["bids"] == count
    assert result["median_ms"] >= 0


def test_invalid_chain_size():
    with pytest.raises(ValueError):
        make_chain(0)
