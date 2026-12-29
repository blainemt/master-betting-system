# Round 1468 — opponent-adjusted NBA form on older games

## Head-coach review
R1467 finally challenged the price-free model on earlier seasons, but it failed to beat Elo after adjustment, lacked injury and close data, and needed a correction for mislabeled play-in games. The 2023–26 sample is already closed. We tested the existing opponent-adjusted margin feature on the separate older sample, without changing a live model. It did not clear the statistical hurdle either. The repeated status-only rounds, and prior re-use of closed samples, did not establish an edge; the next real drill is a custody-backed forward market comparison, not another claim based on this history.

## Results: no promotion
On **5,224** nonneutral NBA games, Dec 27, 2018–Apr 9, 2023, the first 500 earlier games warm up the training. The candidate / R1467 base / Elo home-win log losses were **0.634731 / 0.635951 / 0.636714**; Brier scores were **0.221884 / 0.222536 / 0.222926**. Lower is better. Fitting is walk-forward by date, but the historical sample is exposed and the research choices are adaptive.

| Candidate minus comparator | Log-loss difference [simultaneous 95% CI], Holm p | Brier difference [simultaneous 95% CI], Holm p |
|---|---|---|
| R1467 base | −0.001220 [−0.003321, +0.000850], 0.964 | −0.000652 [−0.001588, +0.000290], 0.500 |
| Elo | −0.001983 [−0.007658, +0.003636], 1.000 | −0.001042 [−0.003510, +0.001412], 1.000 |

The ten-test Holm family includes R1467's four planned tests and this round's six, including four unavailable market comparisons assigned p=1. The R1467 vs Elo adjusted p-values remain 1.000 for both metrics in the expanded family. Intervals are Bonferroni simultaneous percentile intervals from 10,000 paired game bootstraps; they are not Holm-inverted. Games share teams, dates and overlapping fitted histories, none of which the game bootstrap captures. The family does not correct all prior adaptive research.

Descriptive both-side calibration: 70–80% forecasts averaged **74.54%** with **846/1,158 (73.06%)** wins; 80–90% forecasts averaged **83.94%** with **409/514 (79.57%)** wins. Season-level losses are in [results](results.json); those slices are descriptive.

## Model and limitations
The candidate extends R1467's earlier Elo, form, rest, back-to-back and approximate city-to-city scheduled travel features with the fixed R1464 adjusted trailing margin: prior margins corrected using each opponent's pregame Elo and a signed home adjustment. Ratings, form, and results update only after the complete game date. Model fitting and feature scaling use earlier dates only. Neutral games inform later ratings and form but are excluded from scoring. The forecast IDs, dates, results and Elo match R1467 one-to-one. The same-date outcome and neutral-update test passed. R1467's source correction excluded 13 mislabeled play-in games after its initial look; that correction and exposed history limit interpretation.

`data/odds_hist.db` was queried read-only: NBA entries in `prop_lines` are player points, rebounds, assists and threes; no game moneyline close is available. Thus the requested de-vigged close comparison cannot be made. Authenticated historical pre-tip injuries were not established; they are not a feature. No native Kalshi ask, fee, verified fill or fixed combo was joined, so paper ROI, joint probability at actual payout, and 750x EV are unavailable. Independent forward legs / new paper 750x+ tickets / authenticated fills / hits: **0 / 0 / 0 / 0**. This is not evidence of a tradable edge.

The second look was registered before scoring in `research/codex_manager/look_ledger/NBA_R1468_20261204_LOOK.jsonl`; the sample remains open for at most one additional registered look. No closed or sealed sample was scored. NHL v1 still includes unplayed Dec 4 games, NHL v2 has a Dec 6 gate, and the CBB forward cohort has sample and seal gates. Dec 3 forward looks remain sealed until noon PT. No new forward preregistration was opened. The five hypotheses and precise protocol are in [PREREG](PREREG.md).

Verification: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q research/codex_buckwild_2026-11-17/round_1468/test_date_isolation.py` passed; `score.py` reproduced these results. Approximately 11 GB was free after the run, below the 25 GB threshold. This round created no bulky derived files eligible for useful compression; other people's data and files were left untouched. No bets or orders were placed.
