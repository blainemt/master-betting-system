# Kalshi NCAAF bowl/CFP ladder log (forward-only)

Script: `../bowl_ladder_logger.py` (read-only public Kalshi market-data API; no auth, no orders).
Started 2026-12-08 3:28 PM PT by NCAAF Specialist (approved by Blaine 3:22 PM PT). Stops itself after Jan 20 2027 (Jan 21 00:00 PT).

- Files: `ladders_YYYY-MM-DD.csv.gz` (PT day, one gzip stream). Read with `zcat ladder_log/ladders_*.csv.gz`.
- Each pass begins with `#pass,<ts_utc>,<ts_pt>,n=<rows>,game=..,spread=..,total=..,teamtotal=..,px=cents`
  then rows: `ticker,strike,yes_bid_cents,yes_ask_cents,last_cents,volume,open_interest`.
  Prices are integer cents. Strike is blank for winner (KXNCAAFGAME) markets. Volume/OI are contracts (may be fractional).
- Series logged: KXNCAAFGAME, KXNCAAFSPREAD, KXNCAAFTOTAL, KXNCAAFTEAMTOTAL (status=open).
- Cadence: every 45 min. A pass is skipped if the previous logged pass is < 10 min old.
- Disk cap: 45 MB of data files; passes stop being written past that.
- Note: passes at 15:25:40, 15:25:47 and 15:25:54 PT on Dec 8 are near-duplicate startup/test passes (same prices).

Commands (from research/ncaaf_specialist):
- start:  `setsid nohup nice -n 19 python3 bowl_ladder_logger.py supervise >> ladder_log/nohup.out 2>&1 < /dev/null &`
- status: `python3 bowl_ladder_logger.py status`
- stop:   `python3 bowl_ladder_logger.py stop`
