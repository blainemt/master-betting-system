# Data Guardian backfill, Dec 9 2026 ~6:03 AM PT

Dec 8 boxes missing from data/raw/nba_box and data/raw/nhl_box because app.py (daily `data` job) has been down since ~6:26 PM PT Dec 8.
Produced by calling the existing fetchers in models/fetch_data.py (`nba_day`/`nba_one`, `nhl_one`) with RAW redirected to this folder. Nothing in data/raw was touched.

- nba_box/: 401937079 (BOS@ATL), 401937080 (SA@MEM) — ESPN summary boxscore players.
- nhl_box/: 2026020486–2026020495 (all 10 Dec 8 NHL games, gameState OFF/FINAL) — api-web.nhle.com boxscore.

To merge: copy into data/raw/nba_box and data/raw/nhl_box with `cp -n` (the owner of those folders decides).
