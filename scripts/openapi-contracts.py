"""Generate or check HTTP contracts without starting services or connecting to a database."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import create_app  # noqa: E402
SCHEMA = ROOT / "contracts/openapi.json"
TYPES = ROOT / "frontend/src/generated/openapi.d.ts"
GENERATOR = ROOT / "tools/openapi/node_modules/.bin/openapi-typescript"


def generate(directory: Path) -> tuple[Path, Path]:
    app = create_app(
        app_origin="https://casa.example",
        jwt_secret="j" * 32,
        audit_hmac_secret="a" * 32,
        pseudonym_secret="p" * 32,
    )
    schema = directory / "openapi.json"
    types = directory / "openapi.d.ts"
    schema.write_text(
        json.dumps(app.openapi(), sort_keys=True, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    subprocess.run([str(GENERATOR), str(schema), "-o", str(types)], check=True, cwd=ROOT)
    return schema, types


def matches(source: Path, target: Path) -> bool:
    return target.exists() and source.read_bytes() == target.read_bytes()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        generated = generate(Path(temp))
        for source, target in zip(generated, (SCHEMA, TYPES), strict=True):
            if args.check:
                if not matches(source, target):
                    raise SystemExit(f"Contrato desatualizado: {target.relative_to(ROOT)}")
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())


if __name__ == "__main__":
    main()
