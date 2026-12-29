# FBQ-244 Daily $1 Compounding Rollover

## Verdict

**NO EDGE.** No empirically ranked policy has a positive date-clustered
post-fee ROI lower confidence bound in both F1 and F2. The apparent positive
returns are sparse selections (20 F1 slates and 10 F2 slates at the best
headline variants), with ruin on the chronological $1 path. No historical
ranked cell pool qualified for the zero-refit Dec 2026 real-ask replay.

## Data and fixed split

- Historical panel: `research/freebuff_runs/fs_parlay_legs.parquet`, 949,968 usable rows after excluding Nov 28-29.
- F1: train 2023-24, test 2024-25. F2: train 2023-24 and 2024-25, test 2025-26.
- Forward panel: `fs_parlay_forward_legs.parquet`, 58,179 usable rows after the same date exclusion.
- The available schema has `market`, not separate `market_type` and `stat`; the leaderboard therefore uses `(sport, market, side, ask_band)` and does not invent a missing field.
- Historical `ask` values are book/translated proxies, not executable Kalshi asks. The forward panel is the only real-ask panel.
- `f_p_model` was not read for ranking or selection. No SQLite database was opened.

## Method

Training cells are ranked by realized `hit_rate - mean ask` and by
`Wilson_low - mean ask - exact taker fee`; cells require at least 50 training
observations, with the top 50 positive-LCB cells retained. Daily selections
use distinct `gid`s and the best feasible empirical-score combination at each
target multiplier and K. The grid contains 7 target multipliers, 5 K values,
3 execution assumptions, and 3 banking rules: 945 rows across F1, F2, and the
forward replay. Taker fee is
`ceil(0.07*p*(1-p)*100)/100`; maker stress fee is the same formula with 0.0175.
RFQ combo execution applies the observed derived-panel median pre-fee haircut
of 0.615 as a stress proxy, not as a claimed quote.

Date-block bootstrap confidence intervals use 1,000 replicates. The JSON
contains BH and Holm fields across all tested variants. The composite rollover
outcome is a daily slate outcome; the available game-level component labels do
not identify a separate independent composite payout, so game-clustered
rollover CIs are not claimed. This is a limitation, not an imputed result.

## Primary results

| Fold | Best pure-rollover variant by point ROI | Selected days | ROI % | Date-bootstrap 95% CI % | Chronological final wealth | Ruin |
|---|---|---:|---:|---:|---:|---:|
| F1 | 10x, K=2, maker/taker single | 20 | +35.70 | [-100.00, +239.61] | $0.00 | 100% |
| F2 | 25x, K=6, maker/taker single | 10 | +120.40 | [-100.00, +561.20] | $0.00 | 100% |

The more populated F1 1.3x/K=1 variant has +7.50% point ROI but CI
[-0.16%, +0.31%] and 99.2% chronological ruin. The F2 5x/K=2 variant has
+72.29% point ROI but CI [-0.34%, +2.05%] and 100% ruin. No F1/F2 policy
simultaneously has a positive lower CI; BH q therefore does not meet 0.05.

## Forward real-ask sanity check

The zero-refit pool ranked on all historical seasons had no selected cell with
usable overlap in the forward real-ask panel for the tested target/K grid.
Consequently all 315 forward variants have zero selected slates. This is an
availability failure of the frozen empirical pool, not evidence of a positive
or negative real-ask edge. It prevents the `EDGE` gate from passing.

## Exact break-even leg edge

For equal per-leg ask `a`, the required per-leg hit probability is
`(a^K + fee(a^K))^(1/K)` for taker execution. The table reports required hit
probability minus ask in percentage points, using the exact rounded fee.

| Target | K=1 | K=2 | K=3 | K=4 | K=6 |
|---:|---:|---:|---:|---:|---:|
| 1.3x | 2.00 | 6.48 | 5.85 | 4.98 | 3.72 |
| 1.5x | 2.00 | 9.81 | 8.60 | 7.41 | 5.59 |
| 2x | 2.00 | 14.56 | 13.99 | 11.95 | 9.19 |
| 3x | 2.00 | 19.55 | 20.02 | 17.99 | 13.92 |
| 5x | 2.00 | 23.63 | 26.09 | 24.23 | 19.57 |
| 10x | 1.00 | 26.36 | 32.11 | 31.12 | 26.13 |
| 25x | 1.00 | 26.90 | 37.07 | 37.95 | 33.48 |

## Artifacts and limitations

- Metrics: `fbq244_daily_1dollar_compounding_rollover.json`.
- Reproducible script: `fbq244_daily_1dollar_compounding_rollover.py`.
- The requested root-level `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nfl_dataset.parquet`, and `fs_ncaab_features.parquet` were not present; equivalent derived panels were present in this research directory and were not rebuilt.
- No roster/physicality field was needed by this empirical hit-rate ranking; no missing physicality proxy is asserted.
