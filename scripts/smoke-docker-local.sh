#!/usr/bin/env bash
set -euo pipefail

# Run only against the disposable database in this project's local Compose network.
root=$(cd "$(dirname "$0")/.." && pwd)
image=${1:-casa-de-leiloes:verify}
postgres=$(docker compose -f "$root/compose.yaml" ps -q postgres)
if [ -z "$postgres" ]; then
  echo "Local Compose PostgreSQL is required." >&2
  exit 1
fi
network=$(docker inspect "$postgres" --format '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{end}}')
docker image inspect "$image" >/dev/null

secret() { python3 -c 'import secrets; print(secrets.token_urlsafe(48))'; }
container=$(docker run --detach --pull=never --network "$network" \
  --publish 127.0.0.1::8000 \
  --env 'DATABASE_URL=postgresql://casa:casa_local_dev@postgres:5432/casa_de_leiloes_test' \
  --env 'ENABLE_DEMO_SEED=1' \
  --env 'APP_ORIGIN=http://localhost:18765' \
  --env "JWT_SECRET=$(secret)" --env "AUDIT_HMAC_SECRET=$(secret)" \
  --env "PSEUDONYM_SECRET=$(secret)" "$image")
trap 'docker rm --force "$container" >/dev/null' EXIT
port=$(docker port "$container" 8000/tcp | awk -F: '{print $NF}')
base="http://127.0.0.1:$port"
ready=0
for attempt in $(seq 1 60); do
  if curl --fail --silent "$base/health" >/dev/null; then
    ready=1
    break
  fi
  if [ "$(docker inspect --format '{{.State.Running}}' "$container")" != true ]; then
    echo "Image stopped before becoming healthy." >&2
    exit 1
  fi
  sleep 1
done
if [ "$ready" != 1 ]; then
  echo "Image health check timed out." >&2
  exit 1
fi
curl --fail --silent "$base/health" | python3 -c 'import json,sys; assert json.load(sys.stdin)["status"] == "ok"'
curl --fail --silent "$base/api/lots" | python3 -c 'import json,sys; json.load(sys.stdin)'
curl --fail --silent "$base/" | python3 -c 'import sys; assert "<html" in sys.stdin.read().lower()'
curl --fail --silent "$base/lots/00000000-0000-4000-8000-000000000002" >/dev/null
docker exec "$container" python -c '
from sqlalchemy import create_engine, text
from app.config import get_settings
engine = create_engine(get_settings().database_url.get_secret_value())
with engine.connect() as connection:
    assert connection.execute(text("SELECT current_database()")).scalar_one() == "casa_de_leiloes_test"
    assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert connection.execute(text("SELECT count(*) FROM users")).scalar_one() >= 3
    assert connection.execute(text("SELECT count(*) FROM lots WHERE is_demo")).scalar_one() >= 1
engine.dispose()
print("PostgreSQL, migrations and seed verified")
'
echo "Docker health, API and SPA verified."
