"""Run startup tasks without printing database exception details."""

import sys


def main() -> int:
    task = sys.argv[1] if len(sys.argv) == 2 else ""
    try:
        if task == "migrate":
            from alembic import command
            from alembic.config import Config

            command.upgrade(Config("alembic.ini"), "head")
        elif task == "seed":
            from app.seed import main as seed

            seed()
        else:
            print("Unknown startup task", file=sys.stderr)
            return 2
    except Exception as error:
        print(f"Startup {task} failed category={type(error).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
