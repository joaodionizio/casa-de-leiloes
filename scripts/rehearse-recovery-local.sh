#!/usr/bin/env bash
# Rehearse only on an isolated, disposable Docker network and PostgreSQL instance.
set -euo pipefail
image=${1:-atrio:rc9}
suffix="$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
network="atrio-rc9-recovery-$suffix"
container="atrio-rc9-pg-$suffix"
temp="$(mktemp -d)"
cleanup() {
  docker rm -f "$container" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
  rm -rf "$temp"
}
trap cleanup EXIT
docker image inspect "$image" postgres:18 >/dev/null
docker network create --internal "$network" >/dev/null
docker run -d --pull=never --name "$container" --network "$network" \
  --network-alias postgres -e POSTGRES_USER=casa -e POSTGRES_PASSWORD=casa_local_dev \
  -e POSTGRES_DB=casa_de_leiloes_test postgres:18 >/dev/null
ready=0
for _ in $(seq 1 60); do
  if docker exec "$container" pg_isready -h 127.0.0.1 -U casa -d casa_de_leiloes_test >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 1
done
[[ "$ready" == 1 ]] || { echo "PostgreSQL did not become ready"; exit 1; }
secret() { python3 -c 'import secrets; print(secrets.token_urlsafe(48))'; }
audit="$(secret)"
run_app() {
  docker run --rm --pull=never --network "container:$container" \
    -e "DATABASE_URL=postgresql://casa:casa_local_dev@127.0.0.1:5432/$1" \
    -e APP_ORIGIN=http://localhost:18765 -e ENABLE_DEMO_SEED=1 \
    -e "JWT_SECRET=$(secret)" -e "AUDIT_HMAC_SECRET=$audit" \
    -e "PSEUDONYM_SECRET=$(secret)" --entrypoint /bin/sh "$image" -c "$2"
}
run_app casa_de_leiloes_test 'python -m app.startup migrate && python -m app.startup seed'
docker exec "$container" pg_dump -U casa -d casa_de_leiloes_test -Fc --no-owner --no-acl > "$temp/backup.dump"
shasum -a 256 "$temp/backup.dump" | awk '{print "Backup SHA-256: " $1}'
docker exec "$container" createdb -U casa atrio_restore
docker exec -i "$container" pg_restore -U casa -d atrio_restore --exit-on-error --no-owner --no-acl < "$temp/backup.dump"
query="SELECT (SELECT version_num FROM alembic_version), (SELECT count(*) FROM users), (SELECT count(*) FROM lots), (SELECT count(*) FROM wallets)"
before="$(docker exec "$container" psql -U casa -d casa_de_leiloes_test -Atc "$query")"
after="$(docker exec "$container" psql -U casa -d atrio_restore -Atc "$query")"
[[ "$before" == "$after" ]] || { echo "Restore mismatch"; exit 1; }
echo "Restored revision and row counts: $after"
run_app atrio_restore 'ATRIO_DIAGNOSTIC_DATABASE_URL=postgresql://casa:casa_local_dev@127.0.0.1:5432/atrio_restore python -m app.financial_audit --verify-crypto'
run_app atrio_restore 'alembic downgrade 0010 && alembic upgrade head'
revision="$(docker exec "$container" psql -U casa -d atrio_restore -Atc 'SELECT version_num FROM alembic_version')"
[[ "$revision" == 0011 ]] || { echo "Migration recovery mismatch"; exit 1; }
echo "Local backup, restore, downgrade and upgrade verified."
