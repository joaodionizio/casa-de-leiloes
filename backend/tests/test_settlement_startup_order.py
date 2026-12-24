"""Exercise the production startup shell without touching a database."""

import os
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize("fail", ["", "migrate", "seed", "uvicorn"])
def test_startup_order_and_fail_fast(tmp_path, fail):
    commands = tmp_path / "commands"
    commands.mkdir()
    log = tmp_path / "order.log"
    for name in ("python", "uvicorn"):
        shim = commands / name
        shim.write_text(
            "#!/bin/sh\n"
            'name="${0##*/}"\n'
            'printf "%s %s\\n" "$name" "$*" >> "$ORDER_LOG"\n'
            '[ "$name" != "$FAIL_COMMAND" ] || exit 1\n'
            'case "$*" in *"$FAIL_COMMAND"*) [ -z "$FAIL_COMMAND" ] || exit 1;; esac\n'
        )
        shim.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{commands}:/usr/bin:/bin",
        "ORDER_LOG": str(log),
        "FAIL_COMMAND": fail,
        "ENABLE_DEMO_SEED": "1",
    }
    script = Path(__file__).resolve().parents[1] / "scripts/start.sh"
    result = subprocess.run(["/bin/sh", str(script)], env=env, capture_output=True)
    lines = log.read_text().splitlines()
    assert (
        lines[:2]
        == ["python -m app.startup migrate", "python -m app.startup seed"][: len(lines)]
    )
    assert len(lines) == {"migrate": 1, "seed": 2, "uvicorn": 3, "": 3}[fail]
    if len(lines) == 3:
        assert lines[2].startswith("uvicorn app.main:app ")
        assert (
            "--no-server-header --no-access-log --log-config app/logging.json"
            in lines[2]
        )
    assert (result.returncode == 0) == (not fail)


def test_startup_skips_demo_without_explicit_opt_in(tmp_path):
    commands = tmp_path / "commands"
    commands.mkdir()
    log = tmp_path / "order.log"
    for name in ("python", "uvicorn"):
        shim = commands / name
        shim.write_text('#!/bin/sh\nprintf "%s\\n" "${0##*/}" >> "$ORDER_LOG"\n')
        shim.chmod(0o755)
    env = {**os.environ, "PATH": f"{commands}:/usr/bin:/bin", "ORDER_LOG": str(log)}
    env.pop("ENABLE_DEMO_SEED", None)
    script = Path(__file__).resolve().parents[1] / "scripts/start.sh"
    subprocess.run(["/bin/sh", str(script)], env=env, check=True)
    assert log.read_text().splitlines() == ["python", "uvicorn"]
