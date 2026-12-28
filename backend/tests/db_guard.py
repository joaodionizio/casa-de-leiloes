"""Fail-closed policy for this repository's disposable PostgreSQL database."""

import ipaddress
import os
import socket
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Connection, make_url

TEST_DB_NAME = "casa_de_leiloes_test"
DEV_DB_NAME = "casa_de_leiloes_dev"
ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
_resolve = socket.getaddrinfo
DOCKER_NETWORKS = tuple(
    ipaddress.ip_network(net)
    for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
)


class UnsafeTestDatabaseError(RuntimeError):
    pass


def assert_no_libpq_environment() -> None:
    # libpq can use PGHOSTADDR, PGSERVICE, PGOPTIONS etc. independently of
    # SQLAlchemy's URL. Do not allow inherited connection configuration.
    if any(name.startswith("PG") for name in os.environ):
        raise UnsafeTestDatabaseError(
            "Remove inherited PG* environment variables before running tests."
        )


def _in_container() -> bool:
    return Path("/.dockerenv").is_file() or Path("/run/.containerenv").is_file()


def _compose_addresses() -> set[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    # The service name is trusted only on an internal container network.
    # Reject public, loopback, mixed or unresolvable DNS answers.
    addresses = {
        ipaddress.ip_address(info[4][0])
        for info in _resolve("postgres", None, type=socket.SOCK_STREAM)
    }
    if not addresses or any(
        not any(address in network for network in DOCKER_NETWORKS)
        for address in addresses
    ):
        raise ValueError
    return addresses


def _validated_url(raw: str) -> URL:
    try:
        url = make_url(raw)
        if url.drivername not in ("postgresql", "postgresql+psycopg"):
            raise ValueError
        # Reject ALL query options (including repeated host, hostaddr, service,
        # options and Unix sockets). Never allow libpq to infer the destination.
        if url.query or not url.host or not url.username or not url.password:
            raise ValueError
        if url.port is not None and not 1 <= url.port <= 65535:
            raise ValueError
        host = url.host
        if host == "localhost":
            # Avoid hosts-file/DNS resolution for localhost.
            host = "127.0.0.1"
        elif host == "postgres" and _in_container():
            # Exact Compose service name, only inside a container.
            # Pin to a validated numeric address; libpq must not resolve the
            # alias a second time after validation.
            host = str(min(_compose_addresses(), key=lambda ip: (ip.version, int(ip))))
        else:
            address = ipaddress.ip_address(host)
            if "%" in host or (
                isinstance(address, ipaddress.IPv6Address)
                and address.ipv4_mapped is not None
            ):
                raise ValueError
            if not address.is_loopback:
                # A canonicalized Compose URL is revalidated by each helper.
                # No arbitrary private IP is allowed, only the service's address.
                if (
                    not _in_container()
                    or not any(address in network for network in DOCKER_NETWORKS)
                    or address not in _compose_addresses()
                ):
                    raise ValueError
            host = str(address)
        return url.set(
            drivername="postgresql+psycopg", host=host, port=url.port or 5432
        )
    except (ValueError, TypeError, AttributeError):
        raise UnsafeTestDatabaseError(
            "Database URL must use explicit credentials and an authorized "
            "loopback or Compose host, with no query options."
        ) from None
    except Exception:
        raise UnsafeTestDatabaseError("Invalid database URL.") from None


def assert_safe_test_target(test_url: str | None, dev_url: str | None) -> str:
    """Validate without connecting or echoing supplied values."""
    assert_no_libpq_environment()
    if not test_url:
        raise UnsafeTestDatabaseError(
            "TEST_DATABASE_URL is not set; refusing to run integration tests."
        )
    test = _validated_url(test_url)
    if dev_url:
        dev = _validated_url(dev_url)
        # Database identity must not depend on credentials, ports or aliases.
        if test.database == dev.database:
            raise UnsafeTestDatabaseError(
                "TEST_DATABASE_URL is equal to DATABASE_URL in database name."
            )
        if dev.database != DEV_DB_NAME:
            raise UnsafeTestDatabaseError(
                "DATABASE_URL must name the dedicated development database."
            )
    if test.database != TEST_DB_NAME:
        raise UnsafeTestDatabaseError(
            "TEST_DATABASE_URL must name the dedicated test database."
        )
    return test.render_as_string(hide_password=False)


def configure_test_environment() -> str:
    """Use explicit environment values only; never fall back to a .env file."""
    dev_url = os.environ.get("DATABASE_URL")
    if not dev_url:
        raise UnsafeTestDatabaseError("DATABASE_URL must be explicitly set.")
    test_url = assert_safe_test_target(os.environ.get("TEST_DATABASE_URL"), dev_url)
    # Even app lifecycle and fixtures that use the default application engine
    # must use the disposable database, not the development one.
    for key in tuple(os.environ):
        if key.upper() in ("DATABASE_URL", "TEST_DATABASE_URL"):
            del os.environ[key]
    os.environ["DATABASE_URL"] = test_url
    os.environ["TEST_DATABASE_URL"] = test_url
    return test_url


def assert_connection_is_test_database(connection: Connection, expected: str) -> None:
    if expected != TEST_DB_NAME:
        raise UnsafeTestDatabaseError("Unexpected test database name.")
    actual = connection.execute(text("SELECT current_database()")).scalar_one()
    if actual != TEST_DB_NAME:
        raise UnsafeTestDatabaseError(
            "current_database() is not the dedicated test database."
        )


def assert_connected_to_test_database(test_url: str) -> None:
    safe_url = assert_safe_test_target(test_url, None)
    engine = create_engine(safe_url)
    try:
        with engine.connect() as connection:
            assert_connection_is_test_database(connection, TEST_DB_NAME)
    finally:
        engine.dispose()


def alembic_config(database_url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = assert_safe_test_target(database_url, None)
    config.attributes["configure_logger"] = False
    return config


def reset_test_database(test_url: str) -> None:
    """Recreate only the dedicated test schema and migrate to head."""
    test_url = assert_safe_test_target(test_url, None)
    engine = create_engine(test_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            assert_connection_is_test_database(connection, TEST_DB_NAME)
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
    finally:
        engine.dispose()
    command.upgrade(alembic_config(test_url), "head")
