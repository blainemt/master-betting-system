# Read-only Kalshi market listener (KMS-15)

Always-on, strictly read-only capture of Kalshi sports market data into the lake bronze layer.
Built Dec 30 2026 (PT) by Kalshi Market Scout.

## Files
- `scripts/kalshi_readonly_listener.py` - the listener.
- `scripts/kalshi_readonly_listener_supervisor.sh` - restart wrapper (`start|stop|restart|status`).
- `tests/test_kalshi_readonly_listener.py` - signing (dummy key), trading-key guard, GET-only guard, parsing, writer/disk pause/retention.
- Runtime (gitignored `data/logs/`): `data/logs/kalshi_readonly_listener/{supervisor.pid,listener.pid,status.json,listener.log,supervisor.log,listener.out}`.

## Credentials and safety
- Uses only `KALSHI_READONLY_API_KEY_ID` / `KALSHI_READONLY_PRIVATE_KEY`. The key is a base64 PKCS#8 DER Ed25519 key (PEM also accepted). Signs `timestamp_ms + METHOD + path` (path without query) with `key.sign()`, no PSS.
- Guard refuses to start if `KALSHI_LISTENER_KEY_ENV` / `KALSHI_KEY_ENV` names the trading key, if `KALSHI_LISTENER_USE_TRADING_KEY` is set, or if the read-only key id equals `KALSHI_API_KEY_ID`. Exit code 3 stops the supervisor.
- REST is GET-only (any other method raises). Websocket sends only subscribe / update_subscription / unsubscribe / list_subscriptions.
- No orders, cancels, RFQ or quote creation. No project DB is opened.

## Streams
| stream | source | content |
|---|---|---|
| `rfq` | ws `communications` | `type` `c` = sports rfq_created (rfq_id, market_ticker, n_legs, core_legs, leg_sports, legs as comma list, `:n` marks a NO leg, target_cost/contracts when present), `d` = rfq_deleted for a sports RFQ seen created (lifetime_ms_obs), rfq_batch_created/deleted, quote_* only if on an RFQ this account created |
| `ticker` | ws `ticker` (all markets, filtered to Sports series) | price, yes_bid/ask, spread, top sizes, volume, open_interest (ws values halved to match REST), last_trade_size |
| `trade` | ws `trade` (filtered to Sports series) | yes/no price, count, taker_side |
| `orderbook_top` | ws `orderbook_delta` conflated 1 s, up to 1000 core game markets (prewarm-pool legs first, then near-guaranteed legs, then volume) | written when top changes: yes_bid/ask, sizes, spread, depth of top 3 levels each side, top-3 levels |
| `lifecycle` | ws `market_lifecycle_v2` / `event_lifecycle` (Sports series) | market state changes |
| `market_snapshot` | REST GET /markets every 300 s | every open core-sport (NBA, NHL, NFL, NCAAB, NCAAF, MLB) game-dated market expiring within 72 h: bid/ask/spread both sides, sizes, volume, volume_24h, open_interest, last price, times, strike |
| `market_poll` | REST polling fallback, only while ws is down | same fields as snapshot plus `poll_fallback: true`; RFQ polling rows go to `rfq` with `type: rfq_poll` |

Quote limitation: Kalshi sends QuoteCreated/Accepted/Executed only to the quote creator or the RFQ creator, and GET /communications/quotes requires creator_user_id or rfq_creator_user_id (403 otherwise). A read-only listener therefore sees other users' RFQs but not makers' quotes on them.

## Layout
`data/lake/layer=bronze/source=kalshi_listener/stream=<name>/date=YYYY-MM-DD/hour=HH/part-<HHMMSS>-<pid>.jsonl.zst`
Hive-style, matching `data/lake/layer=bronze/...`. Date/hour are UTC. Files are concatenated zstd frames (usually every 10 s, or sooner when the buffer reaches 4 MiB; each flush may contain several frames); read with `zstd -dc file | ...` or DuckDB `read_json('...', format='newline_delimited', compression='zstd')`. Falls back to `.jsonl.gz` if `zstd` is missing.

## Retention and disk guard
- Keeps 7 days; total cap 3 GB (oldest hour partitions deleted first), checked every 15 min.
- Pauses writes (process keeps running, drops counted in status `rows_dropped`) when free space < 6 GB or lake > 1.05 x cap; resumes when free > 6.6 GB and lake <= cap.

## Operate
```
bash scripts/kalshi_readonly_listener_supervisor.sh start    # idempotent
bash scripts/kalshi_readonly_listener_supervisor.sh status   # pids + status.json
bash scripts/kalshi_readonly_listener_supervisor.sh restart
bash scripts/kalshi_readonly_listener_supervisor.sh stop
```
Not installed in cron; after a box reboot run `start` again.

## Memory limits
- RFQ matching index: at most 60,000 entries, expiring after 10 minutes. Updates from the websocket and the maintenance thread share a lock.
- Output buffer: flushed every 10 seconds or when it reaches 4 MiB, compressed in chunks of about 2 MiB; at most 32 MiB buffered.
- Orderbooks: limited to the selected markets; determined or settled markets and markets absent from the latest open-universe snapshot are removed and unsubscribed.
- Reconnects clear orderbooks, last-top cache, pending subscriptions and sequence counters.
- Allocator: at most 2 glibc arenas; unused memory is returned every 60 seconds and after reconnects.
- Watchdog: at 250 MB RSS (also during startup), the listener flushes and exits with code 75; the supervisor starts it again.
