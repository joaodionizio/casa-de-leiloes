import ipaddress
import os
import secrets
import socket
from collections.abc import Iterator

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

# JWT_SECRET dos testes (Story 2.2, P1 a): gerado a cada execução e sempre
# sobrescrito, nunca o do backend/.env. Precisa existir antes de qualquer import
# de `app.main`, que cria a aplicação no import. O valor nunca é impresso.
os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
# Segredos de integridade (Story 3.4, P5): também gerados a cada execução, sempre
# sobrescritos, distintos entre si e do JWT_SECRET, e nunca impressos.
os.environ["AUDIT_HMAC_SECRET"] = secrets.token_urlsafe(48)
os.environ["PSEUDONYM_SECRET"] = secrets.token_urlsafe(48)
for name in (
    "AUDIT_HMAC_KEYS",
    "AUDIT_ACTIVE_KEY_ID",
    "PSEUDONYM_KEYS",
    "PSEUDONYM_ACTIVE_KEY_ID",
):
    os.environ.pop(name, None)
assert (
    len({os.environ["JWT_SECRET"], os.environ["AUDIT_HMAC_SECRET"]}) == 2
    and len({os.environ["JWT_SECRET"], os.environ["PSEUDONYM_SECRET"]}) == 2
    and os.environ["AUDIT_HMAC_SECRET"] != os.environ["PSEUDONYM_SECRET"]
)

from app.config import get_origin_settings, get_settings  # noqa: E402
from app.db import create_db_engine, create_session_factory  # noqa: E402
from tests.db_guard import (  # noqa: E402
    UnsafeTestDatabaseError,
    assert_connected_to_test_database,
    assert_connection_is_test_database,
    assert_safe_test_target,
    configure_test_environment,
)
from tests.db_guard import (  # noqa: E402
    alembic_config as alembic_config,
)
from tests.db_guard import (  # noqa: E402
    reset_test_database as reset_test_database,
)

COMPOSE_HINT = "Suba o banco com: docker compose up -d --wait postgres"

_test_database_url: str | None = None

# Guarda de rede (Story 2.3, CAP-7): o `verify` nunca fala com a internet. Só
# loopback resolve; qualquer outro host é anotado aqui e reprova o teste.
BLOCKED_HOSTS: list[str] = []
_real_getaddrinfo = socket.getaddrinfo


@pytest.fixture(autouse=True)
def control_background_settlement(request, monkeypatch):
    """Legacy HTTP/transport tests control their writers explicitly.

    Only the app's lifecycle adapter is replaced. Direct scheduler tests use the
    real class; marked lifecycle tests also exercise the real startup and loop.
    No product switch can disable catch-up in production.
    """
    if request.node.get_closest_marker("settlement_lifecycle"):
        return
    from app import main

    class ControlledScheduler(main.SettlementScheduler):
        async def catch_up(self):
            pass

        def start(self):
            pass

    monkeypatch.setattr(main, "SettlementScheduler", ControlledScheduler)


def _is_loopback(host: object) -> bool:
    if host is None:
        return True
    name = host.decode() if isinstance(host, bytes) else str(host)
    if name == "localhost":
        return True
    try:
        return ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False


def guarded_getaddrinfo(host, *args, **kwargs):  # type: ignore[no-untyped-def]
    """Substitui `socket.getaddrinfo`: loopback passa, o resto é anotado e recusado.
    O libpq (PostgreSQL) resolve em C e não passa por aqui."""
    if not _is_loopback(host):
        BLOCKED_HOSTS.append(str(host))
        raise OSError(f"network access blocked in tests: {host}")
    return _real_getaddrinfo(host, *args, **kwargs)


@pytest.fixture(autouse=True)
def fail_on_external_network() -> Iterator[None]:
    """Reprova o teste que tentou resolver um host externo, mesmo que o código sob
    teste tenha transformado a falha em outra resposta (ex.: 503)."""
    BLOCKED_HOSTS.clear()
    yield
    blocked = list(BLOCKED_HOSTS)
    BLOCKED_HOSTS.clear()
    if blocked:
        pytest.fail(f"teste tentou acessar a rede externa: {', '.join(blocked)}")


def pytest_sessionstart(session: pytest.Session) -> None:
    """Prepara o banco de teste uma vez por sessão; nunca pula, falha com mensagem."""
    global _test_database_url
    socket.getaddrinfo = guarded_getaddrinfo  # type: ignore[assignment]
    try:
        test_url = configure_test_environment()
        get_settings.cache_clear()
        get_origin_settings()
        assert_connected_to_test_database(test_url)
        reset_test_database(test_url)
    except ValidationError:
        pytest.exit("APP_ORIGIN ausente ou inválida.", returncode=3)
    except UnsafeTestDatabaseError as error:
        pytest.exit(f"Unsafe test database: {error}", returncode=3)
    except OperationalError:
        pytest.exit(
            f"PostgreSQL de teste inacessível. {COMPOSE_HINT}",
            returncode=3,
        )
    _test_database_url = test_url


@pytest.fixture(scope="session")
def test_database_url() -> str:
    assert _test_database_url is not None
    return _test_database_url


@pytest.fixture(scope="session")
def db_engine(test_database_url: str) -> Iterator[Engine]:
    engine = create_db_engine(assert_safe_test_target(test_database_url, None))
    yield engine
    engine.dispose()


@pytest.fixture
def db_session_factory(db_engine: Engine) -> sessionmaker[Session]:
    return create_session_factory(db_engine)


@pytest.fixture
def clean_users(db_engine: Engine, test_database_url: str) -> None:
    """Esvazia receipts, settlements, bids, wallets, lots e users no banco _test
    antes do teste que grava usuários, com a mesma guarda do reset da sessão.

    `lots`, `wallets` e `bids` referenciam `users` (Story 2.4, D11; 3.1; 3.4): o
    PostgreSQL recusa `TRUNCATE users` sozinho. As tabelas vão num comando só, sem
    `CASCADE`, que esconderia uma tabela nova que referencie `users` sem que o teste
    soubesse."""
    with db_engine.begin() as connection:
        assert_connection_is_test_database(
            connection, make_url(test_database_url).database or ""
        )
        connection.execute(
            text(
                "TRUNCATE bid_operations, deposit_operations, auth_sessions, receipts, "
                "lot_settlements, "
                "bids, wallets, lots, users"
            )
        )


@pytest.fixture
def clean_lots(db_engine: Engine, test_database_url: str) -> None:
    """Esvazia receipts, settlements, bids e lots no banco _test, pela mesma guarda
    e respeitando as FKs em um comando sem `CASCADE`."""
    with db_engine.begin() as connection:
        assert_connection_is_test_database(
            connection, make_url(test_database_url).database or ""
        )
        connection.execute(
            text("TRUNCATE bid_operations, receipts, lot_settlements, bids, lots")
        )


@pytest.fixture(autouse=True)
def isolate_rate_budgets(request, monkeypatch):
    """Most suites exercise domain behavior. Dedicated tests exercise real limits."""
    if not request.node.get_closest_marker("rate_limits"):
        from app import rate_limit

        monkeypatch.setattr(rate_limit, "enforce", lambda *args: None)
