#!/bin/sh
# O seed de demonstração exige opt-in explícito.
set -eu
cd "$(dirname "$0")/.."
alembic upgrade head
if [ "${ENABLE_DEMO_SEED:-0}" = "1" ]; then
  python -m app.seed
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-proxy-headers --ws-max-size 1024 --ws-max-queue 4
