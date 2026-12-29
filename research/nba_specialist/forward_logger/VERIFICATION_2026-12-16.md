# Verification run, Dec 16 2026 (~8:40-9:00 PM PT)

All runs: audit.db_touches = 0, no blocked opens; the only data/ files read were data/engine/alt_ladder_v1.json,
data/predictions/nba_<date>*.json and (history seed only) data/raw/nba_v2/box/<eid>.json + data/raw/nba_box/<eid>.json.

| Check | Result |
|---|---|
| Unit tests (python3 -m unittest tests.test_forward_logger) | 11/11 OK (parsers, status map, no-lookahead history, flag formulas, bands/checkpoints, Kalshi implied lines, PMF, idempotent append, DB/write guard, scorecard smoke) |
| history.py --backfill 2026-10-20 --until 2026-12-15 | 383 final games seeded from local JSON caches, 0 fetched, 0 failed (395 after the Dec 16 dry-run grade added 12 finals) |
| verify_lowalt.py hist_miss_rate vs lowalt_yes emp_fail | 6,560 comparable legs: 6,535 exact (same n_prior), 25 within 5 points, 0 larger; 14 missing on one side |
| verify_lowalt.py replay scorecard (archived Dec 3-13 market legs; NOT holdout) | 6,574 legs, 48 games; e.g. low-alt-YES kept hit-ask +0.012 vs dropped -0.030 (in-sample for lowalt_yes, so not new evidence); file replay_lowalt/summary.md |
| log_pregame.py --date 2026-12-17 (real forward log, ~T-19 h, checkpoint adhoc) | 3 games; 44 injury rows (official PDF 19, ESPN 25), 104 lineup rows (no source live yet: NBA.com 404, RotoWire today-only), 6 line rows (ESPN/DraftKings + Kalshi implied), 308 ladder legs (all modeled; 53 mid 40-60c, 92-95 alt 70-95c; Kalshi has only ATL@DEN props listed so far), cond_proj rows for Jrue Holiday (Doubtful; share from his season mean because the 7:36 AM forecast zeroed him) |
| Idempotency | second run in the same 5-min slot appended 0 rows to every stream (308 legs skipped as unchanged) |
| Dry run Dec 16 (--dry-run --include-started, post-tip captures) | 13 games; 424 injury rows (official 137, NBA.com inactive 118, ESPN 86, RotoWire 83), 461 lineup rows (NBA.com confirmed), 13 line rows, 5,690 ladder legs (136 flagged player_out), 44 cond_proj rows |
| grade_slate.py --date 2026-12-16 --dry-run | 12 final games; 5,078 legs graded hit/miss + 170 DNP; Kalshi settlement vs box-score grade mismatches = 0; Kalshi settles DNP as "scalar"; 148 injury players joined to played; starters: 120 flagged confirmed starters all started. Scorecard legs = 0 by design (post-tip asks are settled 0/1) |
