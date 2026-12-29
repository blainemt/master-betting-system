# Round 1471 — NBA opponent-adjusted form on 2013–18 games

## Head-coach review

R1470 tied Elo, did not include authenticated pre-tip injuries, and had no game closing prices. The preceding rounds also closed two samples without establishing a priced edge. This round extended the existing opponent-adjusted form model to the separately open R1470 sample. It remains a near tie with both the baseline and Elo: no promotion. Status-only loops and repeated tests on closed samples do not create evidence; the next valuable drill is a genuinely forward, timestamped injury and market comparison.

## Result: no demonstrated improvement

On **5,636** nonneutral NBA games, January 6, 2014–April 11, 2018, using a 500-game warmup and fitting separately for each date, log loss for the candidate / R1470 baseline / Elo was **0.605245 / 0.605461 / 0.605382**; Brier was **0.209225 / 0.209315 / 0.209260**. Lower is better. This is exposed historical development, not a new prospective holdout.

| Candidate minus comparator | Log-loss difference [simultaneous 95% CI], Holm p | Brier difference [simultaneous 95% CI], Holm p |
|---|---|---|
| R1470 baseline | −0.000216 [−0.002763, +0.002334], 1.000 | −0.000091 [−0.001175, +0.001013], 1.000 |
| Elo | −0.000137 [−0.004770, +0.004670], 1.000 | −0.000035 [−0.002163, +0.002087], 1.000 |

The Holm family includes all **10 prespecified comparisons across R1470 and R1471**, including four unavailable market tests assigned p=1. R1470 versus Elo remains Holm p=1.000 for each metric in the combined family. Intervals are conservative Bonferroni simultaneous 95% percentile intervals from 10,000 paired game bootstraps, not Holm-inverted intervals. Shared teams, dates and overlapping fits are not captured by game resampling. Correction does not account for the broader adaptive research history.

Descriptive both-side calibration: in the 70–80% band, mean prediction **74.87%**, **950/1,294 (73.42%)** wins; in 80–90%, mean **84.33%**, **704/850 (82.82%)** wins. Season-specific results and counts are in `results.json` and are descriptive, not independent tests.

## Inputs, market and parlay readiness

The candidate adds the previously specified R1468 opponent-adjusted prior-20-game margin feature, with five zero pseudo-games, to R1470's earlier Elo, trailing margins, rest, back-to-back and approximate scheduled-city travel. Dates are batched before updates, and all standardization and model fitting use strictly earlier dates. The prior and candidate predictions matched one-to-one on game, date and outcome, with identical Elo. Approximate city distance is not observed travel; venue and schedule custody are not independently verified.

No authenticated historical pre-tip injury data were joined. SQLite opened `data/odds_hist.db` read-only: its NBA price inventory contains only player points, assists, rebounds and threes, not game moneyline closes. The requested paired de-vigged close comparison is **unavailable**. No valid Kalshi asks, fees or fills were joined; paper ROI, actual-fill joint probability and 750x/1000x EV are **unavailable**. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No orders, RFQs or model promotion.

## Custody and verification

The preregistration and second-look entry were committed before scoring. The 2013–18 historical sample remains **OPEN** with two looks, subject to a maximum of three; the separately closed 2018–23 and 2023–26 outcome samples were not used for fitting or scoring. The December 3 forward cohorts remain sealed until noon PT. NHL v1 requires the December 4 games to finish, NHL v2 is gated until December 6 noon PT, and the CBB cohort has sample and seal gates; no forward cohort was opened. Verify with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q research/codex_buckwild_2026-11-17/round_1471/test_date_isolation.py` (1 passed) and the same environment followed by `python3 research/codex_buckwild_2026-11-17/round_1471/score.py`. The synthetic test verifies same-date isolation and later response, including neutral-game updates.

About 11 GB was free at the start, below the 25 GB threshold. This round produced only small derived artifacts; none merits compression, and other people's files and raw data were not touched for disk cleanup.
