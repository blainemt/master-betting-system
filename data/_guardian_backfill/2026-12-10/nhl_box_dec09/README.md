# Guardian backfill: NHL Dec 9 2026 box scores (Dec 10 ~6:10 PM PT)
The app's daily `data` job (normally ~5:11 PM PT) did not run on Dec 10 (app scheduler stalled, then app.py exited ~6:01-6:03 PM PT), so data/raw/nhl_box had no Dec 9 games.
Fetched with existing models/fetch_data.py `nhl_one` (RAW redirected here) from api-web.nhle.com: 2026020496, 2026020497, 2026020498 (all gameState final). data/raw/nhl_box was not touched.
