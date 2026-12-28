-- Run only against the synthetic atrio_perf database.
DO $$ BEGIN
  IF current_database() <> 'atrio_perf' THEN RAISE EXCEPTION 'wrong database'; END IF;
END $$;
EXPLAIN (ANALYZE, BUFFERS) SELECT id FROM lots WHERE auctioneer_id = md5('audit-user-42')::uuid ORDER BY created_at DESC, id DESC;
EXPLAIN (ANALYZE, BUFFERS) SELECT ends_at, id FROM lots WHERE cancelled_at IS NULL AND ends_at <= now() AND NOT EXISTS (SELECT 1 FROM lot_settlements s WHERE s.lot_id = lots.id) ORDER BY ends_at, id LIMIT 100;
EXPLAIN (ANALYZE, BUFFERS) SELECT sequence, bidder_alias, amount_cents, placed_at FROM bids WHERE lot_id = md5('audit-lot-42')::uuid ORDER BY sequence DESC LIMIT 50;
EXPLAIN (ANALYZE, BUFFERS) SELECT DISTINCT lot_id FROM bids WHERE bidder_id = md5('audit-user-123')::uuid;
EXPLAIN (ANALYZE, BUFFERS) SELECT count(*) FROM bids WHERE lot_id = md5('audit-lot-42')::uuid AND bidder_alias = 'Licitante-0000000000000000';
EXPLAIN (ANALYZE, BUFFERS) SELECT id FROM auth_sessions WHERE expires_at <= now() ORDER BY expires_at LIMIT 100;
EXPLAIN (ANALYZE, BUFFERS) SELECT key FROM request_limits WHERE expires_at <= now() ORDER BY expires_at LIMIT 200;
EXPLAIN (ANALYZE, BUFFERS) SELECT id FROM lots WHERE cancelled_at IS NULL;
