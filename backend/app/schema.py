"""Load the complete persistence metadata for Alembic and schema inspection."""

from app import (  # noqa: F401
    bid_operations,
    bids,
    deposit_operations,
    lot_settlement,
    lots,
    rate_limit,
    sessions,
    users,
    wallet,
)
from app.db import Base as Base
