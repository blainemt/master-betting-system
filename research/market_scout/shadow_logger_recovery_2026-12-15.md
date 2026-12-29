# Shadow logger recovery, Dec 15 2026 ~10:02 PM PT

- After the box reset (about 8:44 PM PT Dec 15), shadow_logger.py failed on start at 9:57 PM PT with `sqlite3.DatabaseError: database disk image is malformed`.
- Cause: shadow_quotes.db was corrupted, most likely by the disk-full event (the log shows LOW DISK free=0MB from Dec 15 evening) or the reset. The last captured Kalshi/book poll is Dec 13 3:30 PM PT.
- Recovery: copied the db and its WAL to research/market_scout/shadow_db_check/, then ran a Python iterdump into /workspace/shadow_recover/recovered.db. poll_log (5929), news_events (1349) and windows (1315) were copied directly, and indexes ix_kq and ix_bq were rebuilt. quick_check is ok.
- Row counts match the source for every table except meta_ticker: 8,248 recovered of 10,398. Every tid referenced by kalshi_quotes has a meta_ticker row (0 missing), so the quoted history is intact.
- The corrupt original is kept as research/line_movement/shadow_logger/shadow_quotes.db.corrupt_2026-12-15 (plus its -wal). state.json was backed up to state.json.bak_2026-12-15.
- Restarted with `python3 shadow_logger.py start`: PID 316658, discovered 1,169 tickers for Dec 16. Capture resumes at T-3h before the first Dec 16 tip (17:00 UTC, 9:00 AM PT).
- Gap: no shadow capture from Dec 13 3:30 PM PT to Dec 15 10:02 PM PT. The Dec 15 portion of the Dec 15–21 out-of-sample window is partly lost.
