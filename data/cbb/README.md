# CBB evidence and forecasts

New, isolated CBB data collected for the first independent game-line model.
Season numbers are **ending years**: 2024 means 2023–24. 2023 is warm-up;
2024 is development; 2025 and 2026 are season walk-forward holdouts; 2027 is
the current 2026–27 season. No existing data directory is modified.

- `raw/`: immutable, content-addressed gzip bodies and timestamped SHA256 GET
  receipts for free SportsDataverse/ESPN releases and live ESPN feeds.
- `closing_raw/`: immutable raw ESPN Core odds in batches of at most 100 games,
  including missing-data responses. Each batch has a checksum and game-ID list.
- `schedule_*.parquet`, `team_box_*.parquet`, `player_box_*.parquet`,
  `rosters_*.parquet`: normalized copies of the upstream free releases.
- `scoreboard_*.json`, `summaries/`: current-season scoreboard/summary views
  through a rolling `--through` date (default: today in America/Los_Angeles).
  Collectors will not replace a board that already has more STATUS_FINAL games
  than the incoming payload. Older raw receipts stay in `raw/`. A daily loop
  (`research/cbb/ensure_daily_collect.sh`) keeps these fresh. CBB game-line
  capture is `scripts/ensure_cbb_game_lines.sh` (separate DB/lock from the
  running NBA/NHL/NFL loop).
- `games.parquet`: unique ESPN event IDs, start times, exact final/half scores,
  neutral venue, estimated possessions and normalized tempo. Nonfinal scores
  are missing and cannot train the model.
- `participation.parquet`: player minutes by team and game. A current-season
  player can affect historical continuity only after an earlier game day.
- `roster_continuity_2027.csv`: returning share of 2025–26 minutes among current
  roster IDs. `roster_continuity_snapshots.json` preserves each receipt version
  and retrieval timestamp for as-of use; never backfill a past opener with it.
- `closing_all_books.parquet`: explicitly labeled closing lines/prices for all
  returned providers. `closing_lines.parquet` chooses a fixed-priority provider
  per game before examining outcomes. Missing prices remain missing; closes
  retrieved today are retrospective provider evidence, not contemporaneous quotes.
- `features.parquet`: daily pregame independent forecasts, plus results for
  subsequent evaluation. No future-day result enters a rating fit.
- `oos_predictions.parquet`, `oos_contracts.parquet`: frozen-by-fold 2024–25 and
  2025–26 predictions and paired binary-market evaluations.
- `oos_synthetic_alts.parquet`: **unpriced synthetic thresholds**, for score-
  distribution calibration only. Many rows share the same game. Do not treat
  them as historical offered alt markets or independent betting opportunities.
- `ratings.csv`, `model_config.json`, `production_calibration.json`,
  `current_predictions.parquet`: reproducible model state and forecasts. These
  are derived current views; immutable pretip scoring captures are in research/cbb.
- `kalshi/`: read-only event-by-event market responses, including settlement
  results. No orders, RFQs, balance queries or real-bet writes are involved.

Code, detailed validation, reliability tables, grading and daily commands:
[research/cbb/REPORT.md](../../research/cbb/REPORT.md).

Sources: [SportsDataverse releases](https://github.com/sportsdataverse/sportsdataverse-data/releases),
[hoopR loader definitions](https://github.com/sportsdataverse/hoopR/blob/main/R/load_mbb.R),
[ESPN scoreboards](https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard),
ESPN game summary and Core event odds APIs, public Kalshi market/event GET APIs.
