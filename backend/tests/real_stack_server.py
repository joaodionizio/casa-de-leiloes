"""Launch a fresh, loopback-only real-stack server for Playwright."""

import os
import secrets
from pathlib import Path

import uvicorn
from sqlalchemy.exc import SQLAlchemyError

from tests.db_guard import (
    UnsafeTestDatabaseError,
    configure_test_environment,
    reset_test_database,
)


def main() -> None:
    try:
        test_url = configure_test_environment()
        # No production configuration is needed for Alembic or the seed.
        os.environ.update(
            ENABLE_DEMO_SEED="1",
            APP_ORIGIN="http://127.0.0.1:8765",
            SPA_DIST_DIR=str(Path(__file__).resolve().parents[2] / "frontend/dist"),
            JWT_SECRET=secrets.token_urlsafe(48),
            AUDIT_HMAC_SECRET=secrets.token_urlsafe(48),
            PSEUDONYM_SECRET=secrets.token_urlsafe(48),
        )
        for name in (
            "AUDIT_HMAC_KEYS",
            "AUDIT_ACTIVE_KEY_ID",
            "PSEUDONYM_KEYS",
            "PSEUDONYM_ACTIVE_KEY_ID",
        ):
            os.environ.pop(name, None)
        reset_test_database(test_url)
        from app.seed import main as seed

        seed()
    except UnsafeTestDatabaseError as error:
        raise SystemExit(str(error)) from None
    except SQLAlchemyError:
        raise SystemExit("Cannot prepare the isolated real-stack database.") from None

    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8765,
        proxy_headers=False,
        ws_max_size=1024,
        ws_max_queue=4,
    )


if __name__ == "__main__":
    main()
