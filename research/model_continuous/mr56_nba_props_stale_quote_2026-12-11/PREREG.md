# MR-56 PREREG: does the nightly "NBA props beat the last Kalshi ask" finding survive removing stale quotes? (Blindspots pass 139)
Written 2026-12-11 ~8:05 AM PT, before any Brier, hit, gap or CI number was computed by me in this round. Paper only. No Codex. Nothing live is touched; CALIBRATION_PREREG_V4 and live configs are not edited.

## Pre-scoring disclosure (already seen, not recomputed)
- Nightly REPORT.md (nightly_2026-12-11): Dec 10 NBA all props, last pre-tip quote, Brier p - ask -0.00226 [-0.00418, -0.00055] (1,857 sides / 13 games); 7-date assists -0.0031, rebounds -0.0020 (Holm .0032).
- Blindspots 2026-12-11_nightly-nba-edge-is-stale-quote-rows.md: NBA last quote <=3h before tip -0.00053 [-0.00136, +0.00007] (3,615 / 33 games); >3h -0.00581 [-0.01193, -0.00165] (1,013); 494 of the 1,013 stale rows are Dec 10. Blindspots used 1,500 bootstrap draws; I use 2,000.
- Structural looks only (no outcomes used): 4,628 NBA sides / 33 games / 7 dates (Dec 3-8, Dec 10; no Dec 9), rows per date, and rows with lead <=3h / <=1h / >3h per date. Columns: date, sport, market, game, ticker, side, p (=cal_p served), raw, ask, y, logged_at, tip.

## Data (read-only, committed file)
research/model_continuous/nightly_2026-12-11/health_rows_last.csv.gz (sha256 e8ac1bb5...2f87, written by LAST=1 health2.py: last pre-tip live tracker row per ticker-side, native Kalshi results). Filter sport == 'nba' (markets player_points, player_rebounds, player_assists, player_threes; both sides).
lead_h = (tip - logged_at) in hours.

## Arms (6)
quote filter in {all rows, lead_h <= 3, lead_h <= 1} x dates in {all dates (incl. Dec 10), excluding Dec 10}.

## Metric and inference
- bd = (p - y)^2 - (ask - y)^2 per row; gap = mean(bd). Negative = model better than the ask.
- 95% CI: game-clustered bootstrap, 2,000 draws, seed 20261211, percentile.
- Per-date gap for each arm (and per date within each arm: n, games). Count of dates with gap < 0.
- Also reported (descriptive): number of distinct dates that have >= 1 row in the arm; stale-only rows (lead_h > 3) gap; by stat and by side within each arm; mean hit, p, ask per arm.
- Reproduction check: the all-rows arms should reproduce Blindspots' pooled numbers and the Dec 10 all-rows arm should reproduce -0.00226; any mismatch is reported.

## Decision rule (Blindspots', as relayed)
The NBA unshrunk exemption (w = 1.00 for NBA points/rebounds/assists/threes in CALIBRATION_PREREG_V4) is justified only if, in the qualifying fresh-quote arms (lead <= 3h and lead <= 1h, with Dec 10 included):
1. the 95% CI upper end of the gap stays below 0, AND
2. the arm contains >= 6 distinct dates.
Applied per arm: primary qualifying arm = lead <= 3h, all dates; stricter = lead <= 1h, all dates. The exemption is justified only if BOTH fresh arms pass. Otherwise recommend shrinking NBA toward the ask like the other sports (recommendation only; no edit).
Caveat fixed in advance: there are only 7 NBA dates in total, so the date count condition can fail only if a filter removes a date entirely; the CI condition carries the decision.
Secondary (Blindspots' own wording): assists and rebounds separately at lead <= 1h, CI upper < 0 on >= 6 dates. Descriptive arms excluding Dec 10 are reported but do not decide.
