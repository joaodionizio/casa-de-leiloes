import pytest

from tests.db_guard import UnsafeTestDatabaseError, assert_safe_test_target

DEV = "postgresql://u:p@localhost:5432/casa_de_leiloes_dev"
TEST = "postgresql://u:p@localhost:5432/casa_de_leiloes_test"


def test_accepts_distinct_test_database_and_normalizes() -> None:
    result = assert_safe_test_target(TEST, DEV)
    assert result.startswith("postgresql+psycopg://")


@pytest.mark.parametrize("missing", [None, ""])
def test_aborts_when_test_url_is_missing(missing: str | None) -> None:
    with pytest.raises(UnsafeTestDatabaseError, match="TEST_DATABASE_URL is not set"):
        assert_safe_test_target(missing, DEV)


def test_aborts_when_test_url_equals_dev_url() -> None:
    with pytest.raises(UnsafeTestDatabaseError, match="equal to DATABASE_URL"):
        assert_safe_test_target(DEV, DEV)


def test_aborts_when_urls_differ_only_by_driver_spelling() -> None:
    same = "postgresql+psycopg://u:p@localhost:5432/casa_de_leiloes_dev"
    with pytest.raises(UnsafeTestDatabaseError, match="equal to DATABASE_URL"):
        assert_safe_test_target(same, DEV)


def test_aborts_when_database_name_has_no_test_suffix() -> None:
    url = "postgresql://u:secret-pw@localhost:5432/casa_de_leiloes_prod"
    with pytest.raises(UnsafeTestDatabaseError) as error:
        assert_safe_test_target(url, DEV)
    assert "secret-pw" not in str(error.value)


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("localhost", "127.0.0.1"),
        ("127.0.0.1", "127.0.0.1"),
        ("127.0.0.2", "127.0.0.2"),
        ("[::1]", "::1"),
    ],
)
def test_loopback_destinations(host, expected):
    from sqlalchemy.engine import make_url

    url = f"postgresql://u:p@{host}:5433/casa_de_leiloes_test"
    parsed = make_url(assert_safe_test_target(url, DEV))
    assert parsed.host == expected
    assert parsed.port == 5433


@pytest.mark.parametrize(
    "host",
    [
        "database.example.invalid",
        "localhost.example.invalid",
        "10.0.0.12",
        "192.168.1.20",
        "0.0.0.0",
        "[::]",
        "[2001:db8::1]",
        "[::ffff:127.0.0.1]",
        "localhost.",
        "127.1",
        "2130706433",
        "127.0.0.1,remote.example.invalid",
    ],
)
def test_rejects_non_loopback_or_ambiguous_hosts(host):
    url = f"postgresql://u:secret-marker@{host}/casa_de_leiloes_test"
    with pytest.raises(UnsafeTestDatabaseError) as error:
        assert_safe_test_target(url, DEV)
    assert "secret-marker" not in str(error.value)
    assert host not in str(error.value)


@pytest.mark.parametrize("inside", [True, False])
def test_compose_alias_requires_container(monkeypatch, inside):
    from tests import db_guard

    monkeypatch.setattr(db_guard, "_in_container", lambda: inside)
    monkeypatch.setattr(
        db_guard, "_resolve", lambda *args, **kwargs: [(0, 0, 0, "", ("172.18.0.2", 0))]
    )
    url = "postgresql://u:p@postgres:5432/casa_de_leiloes_test"
    if inside:
        assert "@172.18.0.2:" in db_guard.assert_safe_test_target(url, DEV)
    else:
        with pytest.raises(UnsafeTestDatabaseError):
            db_guard.assert_safe_test_target(url, DEV)


@pytest.mark.parametrize(
    "query",
    [
        "host=remote.example.invalid",
        "hostaddr=198.51.100.1",
        "host=127.0.0.1&host=remote.example.invalid",
        "service=production",
        "options=-csearch_path%3Dother",
        "dbname=production",
        "port=5433",
        "sslmode=require",
        "host=%2Fvar%2Frun%2Fpostgresql",
    ],
)
def test_rejects_connection_query_parameters(query):
    with pytest.raises(UnsafeTestDatabaseError):
        assert_safe_test_target(f"{TEST}?{query}", DEV)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:p@/casa_de_leiloes_test",
        "postgresql://u:p@localhost:0/casa_de_leiloes_test",
        "postgresql://u:p@localhost:65536/casa_de_leiloes_test",
        "postgresql://u:p@localhost/something_else_test",
        "postgresql://u:p@localhost/casa_de_leiloes_test/other",
        "postgresql://localhost/casa_de_leiloes_test",
        "postgresql://u@localhost/casa_de_leiloes_test",
        "postgresql+psycopg2://u:p@localhost/casa_de_leiloes_test",
        "not a URL containing secret-marker",
    ],
)
def test_rejects_ambiguous_or_unauthorized_database(url):
    with pytest.raises(UnsafeTestDatabaseError) as error:
        assert_safe_test_target(url, DEV)
    assert "secret-marker" not in str(error.value)


@pytest.mark.parametrize("variable", ["PGHOSTADDR", "PGSERVICE", "PGOPTIONS", "PGPORT"])
def test_rejects_libpq_environment(monkeypatch, variable):
    monkeypatch.setenv(variable, "secret-marker")
    with pytest.raises(UnsafeTestDatabaseError) as error:
        assert_safe_test_target(TEST, DEV)
    assert "secret-marker" not in str(error.value)


def test_same_database_name_with_different_credentials_and_alias():
    other = "postgresql://different:password@127.0.0.1:5433/casa_de_leiloes_test"
    with pytest.raises(UnsafeTestDatabaseError, match="equal to DATABASE_URL"):
        assert_safe_test_target(TEST, other)


def test_explicit_environment_routes_default_engine_to_test(monkeypatch):
    import os

    from tests.db_guard import configure_test_environment

    monkeypatch.setenv("DATABASE_URL", DEV)
    monkeypatch.setenv("TEST_DATABASE_URL", TEST)
    safe = configure_test_environment()
    assert os.environ["DATABASE_URL"] == os.environ["TEST_DATABASE_URL"] == safe


@pytest.mark.parametrize(
    ("dev", "target"),
    [
        (None, TEST),
        (DEV, None),
        ("postgresql://u:p@remote.example.invalid/casa_de_leiloes_dev", TEST),
        (DEV, "postgresql://u:p@remote.example.invalid/casa_de_leiloes_test"),
    ],
)
def test_environment_fails_closed_before_mutating_variables(monkeypatch, dev, target):
    import os

    from tests.db_guard import configure_test_environment

    for key, value in (("DATABASE_URL", dev), ("TEST_DATABASE_URL", target)):
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)
    with pytest.raises(UnsafeTestDatabaseError):
        configure_test_environment()
    assert os.environ.get("DATABASE_URL") == dev
    assert os.environ.get("TEST_DATABASE_URL") == target


def test_connection_helper_rejects_remote_before_engine_creation(monkeypatch):
    from tests import db_guard

    def forbidden(*args, **kwargs):
        pytest.fail("unsafe URL reached create_engine")

    monkeypatch.setattr(db_guard, "create_engine", forbidden)
    with pytest.raises(UnsafeTestDatabaseError):
        db_guard.assert_connected_to_test_database(
            "postgresql://u:p@production.example.invalid/casa_de_leiloes_test"
        )


def test_reset_and_migration_config_reject_before_connection(monkeypatch):
    from tests import db_guard

    def forbidden(*args, **kwargs):
        pytest.fail("unsafe URL reached create_engine")

    monkeypatch.setattr(db_guard, "create_engine", forbidden)
    remote = "postgresql://u:p@production.example.invalid/casa_de_leiloes_test"
    with pytest.raises(UnsafeTestDatabaseError):
        db_guard.reset_test_database(remote)
    with pytest.raises(UnsafeTestDatabaseError):
        db_guard.alembic_config(remote)


def test_connection_identity_must_be_exact():
    from unittest.mock import Mock

    from tests.db_guard import assert_connection_is_test_database

    connection = Mock()
    connection.execute.return_value.scalar_one.return_value = "other_test"
    with pytest.raises(UnsafeTestDatabaseError):
        assert_connection_is_test_database(connection, "casa_de_leiloes_test")
    connection.execute.reset_mock()
    with pytest.raises(UnsafeTestDatabaseError):
        assert_connection_is_test_database(connection, "other_test")
    connection.execute.assert_not_called()


@pytest.mark.parametrize("address", ["203.0.113.1", "127.0.0.1", "::1", "169.254.1.1"])
def test_compose_alias_must_resolve_to_private_container_network(monkeypatch, address):
    from tests import db_guard

    monkeypatch.setattr(db_guard, "_in_container", lambda: True)
    monkeypatch.setattr(
        db_guard, "_resolve", lambda *args, **kwargs: [(0, 0, 0, "", (address, 0))]
    )
    with pytest.raises(UnsafeTestDatabaseError):
        assert_safe_test_target("postgresql://u:p@postgres/casa_de_leiloes_test", DEV)


def test_lowercase_environment_cannot_override_safe_database(monkeypatch):
    import os

    from tests.db_guard import configure_test_environment

    monkeypatch.setenv("DATABASE_URL", DEV)
    monkeypatch.setenv("TEST_DATABASE_URL", TEST)
    monkeypatch.setenv("database_url", "postgresql://u:p@remote.invalid/production")
    safe = configure_test_environment()
    assert "database_url" not in os.environ
    assert os.environ["DATABASE_URL"] == safe


@pytest.mark.parametrize(
    "url", [None, "postgresql://u:p@remote.example.invalid/casa_de_leiloes_test"]
)
def test_alembic_explicit_test_target_cannot_fall_back_or_connect(monkeypatch, url):
    import sqlalchemy
    from alembic import command
    from alembic.config import Config

    from tests.db_guard import ALEMBIC_INI

    def forbidden(*args, **kwargs):
        pytest.fail("unsafe migration reached create_engine")

    monkeypatch.setattr(sqlalchemy, "create_engine", forbidden)
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["database_url"] = url
    cfg.attributes["configure_logger"] = False
    with pytest.raises(UnsafeTestDatabaseError):
        command.upgrade(cfg, "head")


def test_compose_numeric_target_is_pinned_and_revalidated(monkeypatch):
    from tests import db_guard

    monkeypatch.setattr(db_guard, "_in_container", lambda: True)
    monkeypatch.setattr(
        db_guard,
        "_resolve",
        lambda *args, **kwargs: [(0, 0, 0, "", ("172.18.0.2", 0))],
    )
    pinned = assert_safe_test_target(
        "postgresql://u:p@postgres/casa_de_leiloes_test", DEV
    )
    assert "@172.18.0.2:" in pinned
    assert assert_safe_test_target(pinned, DEV) == pinned
    with pytest.raises(UnsafeTestDatabaseError):
        assert_safe_test_target("postgresql://u:p@172.18.0.3/casa_de_leiloes_test", DEV)


def test_verify_ignores_inherited_targets(tmp_path):
    import os
    import subprocess
    from pathlib import Path

    # Fake every external executable. No Docker daemon, database or browser
    # is touched by this regression of the actual shell entry point.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = """#!/bin/sh
case "$*" in
    "run pytest")
        prefix=postgresql://casa:casa_local_dev@127.0.0.1:5432/casa_de_leiloes
        test "$DATABASE_URL" = "${prefix}_dev" || exit 61
        test "$TEST_DATABASE_URL" = "${prefix}_test" || exit 62
        test -z "${E2E_REAL_BASE_URL+x}" || exit 63
        echo verified-test-targets ;;
esac
exit 0
"""
    for executable in ("docker", "uv", "npm"):
        path = bin_dir / executable
        path.write_text(stub)
        path.chmod(0o755)
    verify = Path(__file__).resolve().parents[2] / "verify.sh"
    result = subprocess.run(
        ["/bin/bash", str(verify)],
        env={
            **os.environ,
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "DATABASE_URL": "postgresql://u:p@remote.example.invalid/production",
            "TEST_DATABASE_URL": "postgresql://u:p@remote.example.invalid/production_test",
            "E2E_REAL_BASE_URL": "https://remote.example.invalid",
            "VERIFY_E2E": "1",
        },
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "verified-test-targets" in result.stdout


def test_guarded_alembic_ends_identity_read_before_migration(monkeypatch):
    from unittest.mock import MagicMock

    import sqlalchemy
    from alembic import command, context
    from alembic.config import Config

    from tests.db_guard import ALEMBIC_INI

    engine = MagicMock()
    connection = engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.scalar_one.return_value = "casa_de_leiloes_test"
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *args, **kwargs: engine)

    class IdentityChecked(Exception):
        pass

    def configure(**kwargs):
        assert kwargs["connection"] is connection
        connection.execute.assert_called_once()
        connection.rollback.assert_called_once()
        raise IdentityChecked

    monkeypatch.setattr(context, "configure", configure)
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["database_url"] = TEST
    cfg.attributes["configure_logger"] = False
    with pytest.raises(IdentityChecked):
        command.upgrade(cfg, "head")
