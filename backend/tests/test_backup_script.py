"""The backup helper must reject connection options that bypass TLS."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "backup-postgres.sh"


@pytest.fixture
def backup_helper(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    script = scripts / SCRIPT.name
    shutil.copyfile(SCRIPT, script)
    binaries = tmp_path / "bin"
    binaries.mkdir()
    dump = binaries / "pg_dump"
    dump.write_text(
        "#!/bin/sh\n"
        'test "$PGGSSENCMODE" = disable || exit 9\n'
        'touch "$BACKUP_TEST_MARKER"\n'
        'for arg in "$@"; do\n'
        '  case "$arg" in --file=*) printf archive > "${arg#--file=}";; esac\n'
        "done\n"
    )
    restore = binaries / "pg_restore"
    restore.write_text("#!/bin/sh\nprintf manifest\n")
    dump.chmod(0o755)
    restore.chmod(0o755)
    marker = tmp_path / "invoked"
    env = dict(
        os.environ,
        PATH=f"{binaries}{os.pathsep}{os.environ['PATH']}",
        BACKUP_TEST_MARKER=str(marker),
    )
    return script, marker, env


@pytest.mark.parametrize(
    "query",
    [
        "",
        "sslmode=disable",
        "sslmode=prefer",
        "sslmode=allow",
        "sslmode=require&sslmode=disable",
        "sslmode=require&ssl=false",
        "sslmode=require&host=%2Ftmp",
        "sslmode=require&gssencmode=require",
        "sslmode=require&service=other",
        "sslmode=require&requiressl=0",
    ],
)
def test_backup_rejects_insecure_options(backup_helper, query):
    script, marker, env = backup_helper
    env["BACKUP_DATABASE_URL"] = (
        f"postgresql://user:synthetic-password-9f82@db.example/db?{query}"
    )
    result = subprocess.run(
        ["bash", str(script)], env=env, capture_output=True, text=True
    )
    assert result.returncode == 2
    assert not marker.exists()
    assert "synthetic-password-9f82" not in result.stdout + result.stderr


@pytest.mark.parametrize("mode", ["require", "verify-ca", "verify-full"])
def test_backup_accepts_explicit_tls(backup_helper, mode):
    script, marker, env = backup_helper
    env["BACKUP_DATABASE_URL"] = (
        f"postgresql://user:synthetic-password-9f82@db.example/db?sslmode={mode}"
    )
    result = subprocess.run(
        ["bash", str(script)], env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert marker.exists()
    assert len(list((script.parents[1] / "backups").glob("*.sha256"))) == 1
    assert "synthetic-password-9f82" not in result.stdout + result.stderr


def test_backup_rejects_socket_url(backup_helper):
    script, marker, env = backup_helper
    env["BACKUP_DATABASE_URL"] = "postgresql:///db?sslmode=require"
    result = subprocess.run(
        ["bash", str(script)], env=env, capture_output=True, text=True
    )
    assert result.returncode == 2
    assert not marker.exists()
