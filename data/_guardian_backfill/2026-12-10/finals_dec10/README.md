# Guardian backfill: Dec 10 2026 NBA/NHL/NFL finals (Dec 10 ~9:00–9:45 PM PT)

Why: app.py (:8787) has been down since ~6:01–6:03 PM PT Dec 10, so its scheduler (daily `data` job, grade jobs, master.db events/finals) is not running and data/raw/nba_box and data/raw/nhl_box get no Dec 10 games. master.db events still show every Dec 10 game as completed=0 (last updated 3:44 PM PT).

What: box scores of games that ESPN / NHL API showed as final, fetched with the existing `models/fetch_data.py` functions (`nhl_one`, `nba_day`, `nba_one`) with RAW redirected to this folder (`backfill.py` here is the exact driver). Non-final games are skipped by the code (NHL `notfinal`) or by `nba_day` (completed only), so rerunning only adds games that have since gone final.
- `nhl_box/`: NHL 2026020499–2026020509 (all 11 Dec 10 games, final).
- `nba_box/`: NBA Dec 10 finals, 11 of 13 as of 9:44 PM PT (UTAH@LAL 401937115 and HOU@LAC 401937117 still in progress; rerun `python3 data/_guardian_backfill/2026-12-10/finals_dec10/backfill.py` from the repo root to add them).
- `nfl_summary/401873109.json`: ESPN summary for MIN@NE (Final, MIN 10, NE 9).
- `esp_*_20261210.json`: ESPN scoreboards at ~9:00 PM PT (some NBA games still in progress then).

Nothing in data/raw, master.db or any other shared file was touched. Promote into data/raw only through the normal pipeline (the app `data` job) or by the owning bot.
