# Correlation Analyst status (updated 2026-12-09 ~01:25 AM PT)

## Done (all committed under research/correlation)
1. Dec 8+ data refresh: rules v2, README v2, `COMPLIANCE.md` (commit 8f8f922fc).
2. `LINEUP_TOI_FEED_SPEC.md` (commit 4871136ff).
3. `lineup_toi_logger.py` (read-only; run for Dec 9 slate: NHL 3 games, 84 player rows, 43 requests all HTTP 200; NBA has no Dec 9 games; NBA path dry-run for Dec 10) and `lineup_backtest.py` + `LINEUP_BACKTEST.md` + `lineup_signal_tests.csv` (minutes/TOI-drop and teammate-out flags: no usable signal, tentative).

## Next
- Run the logger before each slate (T-6h, T-90 min, T-30 min) for ~4 weeks to reach >= 100 flagged legs per side; rerun `lineup_backtest.py test`.
- Fold calibrated-p logging for pp3-style tickets (FW/FX) into Bet Placer so the p-beats-ask rule is auditable.

## Blockers
- None. Snapshots land in `/workspace/correlation_work/lineup_snapshots/` (not in git).
