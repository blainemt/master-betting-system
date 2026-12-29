# Shadow quote logger (Line Movement Watcher)

Multi-night daemon, **Dec 8 - Dec 21 2026 (14 PT nights)**. Each night: Kalshi public quotes every ~60 s from T-3h to tip for NBA / NHL / NCAAB game, spread/total and player-prop tickers we price (+ liquid near-the-line siblings), then idles until the next slate; auto-exits after night 14 (failsafe Dec 22 4 AM PT). Writes only inside this folder.

## Commands (run from anywhere)
```
cd /workspace/master-betting/research/line_movement/shadow_logger
python3 shadow_logger.py start    # idempotent: prints "already running pid=N" and exits 3 if running (safe for a watchdog); refuses >6 starts/10 min (crash-loop guard)
python3 shadow_logger.py status   # pid + STATUS.md
python3 shadow_logger.py stop     # SIGTERM, clean exit within a tick
```
Files: `shadow_quotes.db` (sqlite, WAL, new; read it with `mode=ro`), `shadow_logger.log`, `shadow_logger.pid`, `state.json` (resume state), `firecrawl_credits.jsonl`, `STATUS.md` (3 lines, auto-updated), `PREREG.md`, `analyze_book_lead.py`, `probe_books.jsonl` (60 s source probe).

## Tables (shadow_quotes.db)
- `meta_ticker` (tid, ticker, series, sport, kind game|line|prop, event_ticker, tip_utc/tip_ts, night PT, priced 1 = in our tickets/ledger, title, strike)
- `kalshi_quotes` (ts epoch UTC, tid, yes_bid, yes_ask, no_bid, no_ask, yes_bid_size, yes_ask_size, last_price, volume, volume_24h, open_interest, status) one row per ticker per poll (dollars, contracts)
- `book_quotes` (ts, src_age seconds of CDN age, book fanduel|draftkings|pinnacle|fanduel_fc, sport, home, away, start_utc, kind game|prop, mkey, side, points, price American, flag poll|window|buffer). Outside windows rows are written on change + 10-min heartbeat; inside +-15 min windows every poll; `buffer` rows = look-back dump (<=20 min) when a window opens.
- `news_events` (detect_ts, publish_ts, publish_quality, source, sport, team, player, old/new, detail, window_id), `windows` (sport, team tokens, anchor, start/end), `poll_log` (cadence), `fc_credits`.
Tip time = Kalshi `occurrence_datetime` - 3 h (matches ESPN/NHL tip times checked for 4 games).

## News / release sources
| source | publish time? |
|---|---|
| NBA official injury report PDFs (official.nba.com index, 15-min slots) | yes: filename ET slot (publication within minutes of it) |
| ESPN injuries JSON (NBA, NHL) | yes: per-item `date` |
| ESPN news JSON (NBA/NHL/NCAAB, logged only, no window) | yes: `published` |
| NHL api-web gamecenter landing scratches (every ~3 min, T-3h..tip) | **no** (detect time only) |
| snapshots.db `news_event` (read-only PK tail) | **no** (first_seen_at = our capture time) |

## Book sources (see results in STATUS / report)
FanDuel (content-managed-page league board every minute; event-page prop tabs every minute inside windows) and DraftKings (NBA, NHL game lines; NCAAB league id not found) are fresh to ~1 min. Pinnacle guest (no key) is CDN-cached: `Age` observed 95-471 s, cache-control max-age 905 s, so stored every ~3 min with `src_age` and NOT counted as 1-min. Bovada: 10-min CDN cache, not used. Prop look-back buffer only exists for Pinnacle (stale) - FanDuel props are fetched only after a window opens (limitation).
Firecrawl: fallback only if the FanDuel fetch fails inside a window, <=1 scrape per league per minute, exponential backoff, credits logged; no credit cap (Blaine, Dec 8). STATUS.md warns if a night exceeds 2,000 credits.

## v2 change (Dec 10 2026 4:00 AM PT, Kalshi Market Scout; prereg_2026-12-10_sweep21_shadow_booklead_addendum2.md change 1)
Window-start Kalshi capture. When a news window links to a game (analyzer v2 rule: game tip in [anchor-1h, anchor+6h]; team-token match via NBA/NHL nickname or Kalshi title team, or any game of the sport for a no-token window), every tracked ticker of that game is polled every ~60 s from then until tip+60 s, and a memory-only 30-min look-back of that game's game/line tickers is written to `kalshi_quotes` from window start. The T-3h capture is unchanged (verified identical in a mocked A/B run). New table `kalshi_ext` (one row per linked game: window, ext_start, buffer_rows); `poll_log` gains `kalshi_buf` rows (memory-only look-back polls) and `ext=N` notes on `kalshi` rows. Linked games persist in `state.json` `ext_games`. Extension pauses below 1 GB free disk (base capture continues; logged as LOW DISK). Extra load: <= 7 Kalshi GETs/min for the look-back (Dec 8-10 slates), about 30-46 MB/night worst case. Backup of the previous version: `shadow_logger.py.bak_2026-12-10`.
