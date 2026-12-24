-- Synthetic query planning fixture. Never use for financial or integrity validation.
-- Refuse every database except the disposable audit database.
DO $$ BEGIN
  IF current_database() <> 'atrio_perf' THEN
    RAISE EXCEPTION 'This fixture requires the disposable atrio_perf database';
  END IF;
END $$;

INSERT INTO users (id, email, password_hash, role)
SELECT md5('audit-user-' || n)::uuid, 'audit-' || n || '@example.invalid', 'synthetic',
       CASE WHEN n <= 100 THEN 'AUCTIONEER' ELSE 'BIDDER' END
FROM generate_series(1, 5000) n;
INSERT INTO wallets (user_id) SELECT id FROM users;
INSERT INTO lots (id, auctioneer_id, external_id, image_id, source_url,
                  starting_bid_cents, min_increment_cents, starts_at, ends_at, created_at)
SELECT md5('audit-lot-' || n)::uuid, md5('audit-user-' || (1 + n % 100))::uuid,
       n, '00000000-0000-0000-0000-000000000001', 'https://example.invalid',
       100, 10, now() - interval '120 days', now() + (n % 120 - 90) * interval '1 day',
       now() - n * interval '1 second'
FROM generate_series(1, 30000) n;
INSERT INTO bids (lot_id, sequence, bidder_id, bidder_alias, amount_cents,
                  placed_at, previous_hash, current_hash, canonical_version)
SELECT md5('audit-lot-' || n)::uuid, s,
       md5('audit-user-' || (101 + (n * 17 + s) % 4900))::uuid,
       'Licitante-' || upper(substr(md5(n || ':' || s), 1, 16)), 100 + s * 10,
       now() - interval '1 day', md5(n || ':' || (s - 1)) || md5(n || ':' || (s - 1)),
       md5(n || ':' || s) || md5(n || ':' || s), 1
FROM generate_series(1, 30000) n CROSS JOIN generate_series(1, 10) s;
INSERT INTO auth_sessions (id, user_id, expires_at)
SELECT md5('audit-session-' || n)::uuid, md5('audit-user-' || (101 + n % 4900))::uuid,
       now() + (n % 120 - 60) * interval '1 minute' FROM generate_series(1, 50000) n;
INSERT INTO request_limits (key, window_start, hits, expires_at)
SELECT md5('audit-limit-' || n) || md5('audit-limit-' || n), 0, 1,
       now() + (n % 120 - 60) * interval '1 minute' FROM generate_series(1, 50000) n;
INSERT INTO lot_settlements (id, lot_id, outcome, winner_user_id, winner_alias,
    winning_bid_sequence, final_amount_cents, bid_count, final_hash, anchor_hmac, settled_at)
SELECT md5('audit-settlement-' || n)::uuid, b.lot_id, 'sold', b.bidder_id, b.bidder_alias,
       10, b.amount_cents, 10, b.current_hash, b.current_hash, now()
FROM generate_series(1, 10000) n
JOIN bids b ON b.lot_id = md5('audit-lot-' || n)::uuid AND b.sequence = 10;
INSERT INTO receipts (id, lot_id, settlement_id, winning_bid_sequence, winner_alias,
    final_amount_cents, settled_at, bid_count, final_hash)
SELECT md5('receipt-' || id)::uuid, lot_id, id, winning_bid_sequence, winner_alias,
       final_amount_cents, settled_at, bid_count, final_hash FROM lot_settlements;
ANALYZE;
