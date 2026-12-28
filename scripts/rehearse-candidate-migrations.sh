#!/usr/bin/env bash
# Rehearse the published revision upgrade using synthetic data in an isolated DB.
set -euo pipefail
image=${1:?Pass the locally built candidate image}
suffix="$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
network="atrio-migration-net-$suffix"
database="atrio-migration-db-$suffix"
cleanup() {
  docker rm -f "$database" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker image inspect "$image" postgres:18 >/dev/null
docker network create --internal "$network" >/dev/null
docker run -d --pull=never --name "$database" --network "$network" \
  -e POSTGRES_USER=casa -e POSTGRES_PASSWORD=casa_local_dev \
  -e POSTGRES_DB=casa_de_leiloes_test postgres:18 >/dev/null
ready=0
for _ in $(seq 1 60); do
  if docker exec "$database" pg_isready -h 127.0.0.1 -U casa -d casa_de_leiloes_test >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 1
done
[[ "$ready" == 1 ]] || { echo "PostgreSQL did not become ready" >&2; exit 1; }
migrate() {
  docker run --rm --pull=never --network "container:$database" \
    -e DATABASE_URL=postgresql://casa:casa_local_dev@127.0.0.1:5432/casa_de_leiloes_test \
    --entrypoint alembic "$image" "$@"
}
query() {
  docker exec "$database" psql -v ON_ERROR_STOP=1 -U casa -d casa_de_leiloes_test -Atc "$1"
}
migrate upgrade 0007
docker exec -i "$database" psql -v ON_ERROR_STOP=1 -U casa -d casa_de_leiloes_test >/dev/null <<'SQL'
INSERT INTO users (id, email, password_hash, role) VALUES
  ('00000000-0000-4000-8000-000000000001', 'auctioneer@example.invalid', 'synthetic', 'AUCTIONEER'),
  ('00000000-0000-4000-8000-000000000002', 'bidder@example.invalid', 'synthetic', 'BIDDER');
INSERT INTO wallets (user_id, total_balance_cents, committed_balance_cents) VALUES
  ('00000000-0000-4000-8000-000000000002', 123456, 0);
INSERT INTO lots (id, auctioneer_id, external_id, image_id, source_url,
                  starting_bid_cents, min_increment_cents, starts_at, ends_at, created_at)
VALUES ('00000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001',
        1, '00000000-0000-4000-8000-000000000004', 'https://example.invalid',
        100, 10, now(), now() + interval '1 day', now());
SQL
# Compare only pre-existing columns, including the financial and hash state.
snapshot="SELECT md5(string_agg(row_to_json(t)::text, ',' ORDER BY id)) FROM (
  SELECT l.id, l.auctioneer_id, l.external_id, l.starting_bid_cents,
         l.min_increment_cents, l.bid_count, l.final_hash, l.anchor_hmac,
         w.total_balance_cents, w.committed_balance_cents
  FROM lots l CROSS JOIN wallets w) t"
before="$(query "$snapshot")"
[[ -n "$before" ]]
migrate upgrade head
after="$(query "$snapshot")"
[[ "$before" == "$after" ]] || { echo "Existing data changed" >&2; exit 1; }
[[ "$(query 'SELECT version_num FROM alembic_version')" == 0011 ]]
[[ "$(query "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_name IN ('auth_sessions', 'request_limits', 'deposit_operations', 'bid_operations')")" == 4 ]]
[[ "$(query "SELECT count(*) FROM pg_indexes WHERE schemaname = 'public' AND indexname IN ('ix_bids_bidder_lot', 'ix_settlements_winner_lot', 'ix_lots_pending_end')")" == 3 ]]
echo "Synthetic PostgreSQL upgrade 0007 → 0011 verified."
