#!/bin/sh
# O seed de demonstração exige opt-in explícito.
set -eu
cd "$(dirname "$0")/.."
python -m app.startup migrate
if [ "${ENABLE_DEMO_SEED:-0}" = "1" ]; then
  python -m app.startup seed
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-proxy-headers --no-server-header --no-access-log --log-config app/logging.json --ws-max-size 1024 --ws-max-queue 4
