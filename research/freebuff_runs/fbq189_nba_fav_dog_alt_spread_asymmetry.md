# FBQ-189: NBA Favorite vs Underdog Alt-Spread Asymmetry, Cushions 6.5-16.5 (Walk-Forward)

**Verdict: NO EDGE.** EDGE gate not evaluable (no alt-spread book/Kalshi asks in permitted sources). DEPLOYABLE FIX gate fails: no fat-tail or asymmetric model beats the symmetric Gaussian on OOS Brier with a game-clustered CI upper bound below 0 in both F1 and F2.

## 1. Data and scope

- Source (read-only): `research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv` (3,693 games, ESPN closing home spread, total, final score).
- `data/odds_hist.db` (`?mode=ro`) was checked for schema only: it holds NBA player props (`prop_lines`), events, ledger, runs. It contains no NBA team spread ladder or alt-spread prices, so it was not used for pricing.
- `data/raw/nba_v2/` was inspected: `summary/*.json` has a DraftKings/ESPN main-line `spreadOdds` only, no alt rungs.
- Dropped: 1 game with missing spread/score; 44 games on Nov 28-29 (excluded per protocol). Used: 3,648 games.
- Folds: F1 train 2023-24 (1,216 games) -> test 2024-25 (1,220). F2 train 2023-24..2024-25 (2,436) -> test 2025-26 (1,212). Zero `event_id` overlap asserted.
- F3 (2026-27 YTD): **unavailable**. No 2026-27 rows exist in the permitted sources.
- Nothing was written to the databases. No bets, RFQs, or Kalshi calls.

## 2. Definitions

- `z = home_margin + home_spread` (home residual vs closing line).
- Rung k, home side covers iff `z + k > 0`. Rung k, away side covers iff `z < k`. Pushes excluded. Pick'em games (spread 0) excluded from fav/dog split.
- Fav = side laying points (negative closing spread); Dog = side getting points.
- Cover probabilities: `p_home(k) = P(z > -k)`, `p_away(k) = P(z < k)`.
- The symmetric Gaussian (mu = 0) gives `p_home = p_away = Phi(k/sigma)`, the IDEA-370 baseline.

## 3. Hypothesis 1: per-season fav vs dog hit-rate asymmetry

`dog_minus_fav` = dog-side cover rate minus fav-side cover rate, per cushion, one fav and one dog row per game. Game-clustered 95% bootstrap CI (B=2000). BH across 18 season-cushion cells.

| Season | k=8.5 | k=10.5 | k=12.5 | k=14.5 |
|---|---|---|---|---|
| 2023-24 | +0.0345 [-0.004, +0.077] | +0.0142 [-0.020, +0.050] | +0.0101 [-0.024, +0.043] | 0.0000 [-0.029, +0.028] |
| 2024-25 | +0.0077 [-0.031, +0.049] | +0.0179 [-0.020, +0.053] | +0.0102 [-0.021, +0.043] | +0.0093 [-0.020, +0.039] |
| 2025-26 | +0.0061 [-0.035, +0.048] | +0.0181 [-0.022, +0.054] | +0.0128 [-0.021, +0.045] | +0.0076 [-0.022, +0.038] |
| Pooled | +0.0162 [-0.009, +0.040] | +0.0167 [-0.005, +0.037] | +0.0110 [-0.008, +0.029] | +0.0056 [-0.011, +0.023] |

Full 6.5-16.5 grid is in the JSON (`asymmetry.per_season`).

- Sign: dog > fav in 11 of 12 season-cushion cells at k in {8.5..14.5}. The one exception is an exact tie (2023-24, k=14.5). Strict "every cushion in every season" is therefore not met.
- Significance: no cell is significant. Minimum raw p = 0.043 (2023-24, k=8.5), BH q = 0.426. All pooled CIs include 0.
- Hypothesis 1 is directionally consistent but statistically unsupported.

## 4. Hypothesis 2: margin models vs symmetric Gaussian (fit on train only)

Models: G0 symmetric Gaussian (mu=0, IDEA-370 baseline); G1 Gaussian with fitted mu; T0 symmetric Student-t (mu=0); ST Fernandez-Steel skew-t (pre-specified primary); AL asymmetric Laplace; EMP empirical CDF of train residuals.

Fitted parameters:

| Fold | G0 sigma | ST mu / sigma / nu / gamma | AL kappa | T0 nu |
|---|---|---|---|---|
| F1 | 13.61 (mu=0) | -2.02 / 12.69 / 16.8 / 0.91 | 0.95 | 15.4 |
| F2 | 13.59 (mu=0) | -0.54 / 12.65 / 15.0 / 0.98 | 0.98 | 14.9 |

Negative fitted location in F1 (ST mu = -2.0) is the mechanism that favors dogs in-sample. F2 location is near zero, consistent with the pooled dog-minus-fav effect shrinking.

OOS evaluation, rows with symmetric-Gaussian `p >= 0.80` (fixed set, paired across models), k in {8.5..14.5}:

| Model | F1 dBrier vs G0 [game CI] | F2 dBrier vs G0 [game CI] | Holm p (both folds) |
|---|---|---|---|
| G1 Gaussian fit-mu | +0.000008 [-0.000020, +0.000037] | -0.000006 [-0.000069, +0.000058] | 1.0 |
| T0 sym Student-t | -0.000152 [-0.000367, +0.000053] | -0.000057 [-0.000287, +0.000176] | 1.0 |
| **ST skew-t (primary)** | **-0.000121 [-0.000334, +0.000096]** | **-0.000062 [-0.000299, +0.000168]** | 1.0 |
| AL asym Laplace | -0.000012 [-0.000607, +0.000581] | +0.000207 [-0.000375, +0.000822] | 1.0 |
| EMP empirical | -0.000131 [-0.000374, +0.000139] | -0.000021 [-0.000345, +0.000319] | 1.0 |

Baseline selected rows: F1 n = 9,594 (1,220 games), F2 n = 9,534 (1,212 games). Mean p (G0) = 0.8295 / 0.8299 vs realized 0.8425 / 0.8374. The Gaussian under-predicts the hit rate by about 1.3 pp in F1 and 0.8 pp in F2. ST is closer (mean p 0.838 / 0.839).

- The skew-t and empirical models improve Brier slightly, but CIs cross 0 in both folds. Gate requires CI upper < 0 in both folds: ST fails (upper +0.000096 in F1, +0.000168 in F2).
- Log-loss deltas for ST are -0.00042 (F1) and -0.00022 (F2), also within noise.
- Asymmetric Laplace is worse in F2 (+0.000207), so it is not a robust improvement.

Realized side hit rates on the selected rows (game-clustered CI):
- F1: fav 0.8372 [0.818, 0.857], dog 0.8478 [0.828, 0.867].
- F2: fav 0.8309 [0.810, 0.851], dog 0.8439 [0.823, 0.863].
- The dog side is higher by about 1.1-1.3 pp, but the intervals overlap heavily. A paired difference CI was not computed for the selected rows.

## 5. Hypothesis 3: fee-adjusted ROI and EDGE gate

**Not evaluable.** Alt-spread ask prices do not exist in the permitted sources. The ROI-vs-ask test (dog selection beats book/Kalshi ask plus fees, date-clustered CI > 0 in F1 and F2, BH q <= 0.05) therefore cannot be run. Fabricating asks would violate the "never invent numbers" rule.

What can be stated without asks (fee formula: taker `ceil(0.07 p (1-p) 100)/100`, maker stress `ceil(0.0175 p (1-p) 100)/100`):
- Model-implied break-even ask (max ask where model mean p - ask - taker fee >= 0): 0.80-0.84 depending on model. Maker break-even is higher.
- Realized-hit-implied break-even ask (observed hit rate in place of model p): 0.81-0.83 (dog side 0.83).
- These are thresholds, not observed prices. Any alt-rung ask above about 0.83 would not be positive EV even at the observed hit rate. Actual EV requires real asks.

## 6. Gate outcome

| Gate | Result |
|---|---|
| EDGE (dog alt-spread selection beats ask+fees, CI>0 in F1 and F2, BH q<=0.05) | **Not evaluable** (no alt-rung asks) -> treated as NO EDGE |
| DEPLOYABLE FIX (asymmetric/fat-tail beats G0 on OOS Brier in F1 and F2, game CI upper < 0) | **Fail** (ST: CI upper > 0 in both folds; no model passes) |
| **Overall** | **NO EDGE** |

## 7. Caveats

- F3 (2026-27) unavailable; the walk-forward covers two folds only.
- IDEA-370 (2026-12-17, KILL) reached the same conclusion for the Brier question. This run adds the fav/dog split and fat-tail/asymmetric comparison, which were not in IDEA-370.
- ESPN closing spreads are a single provider series (DraftKings / ESPN BET mix), not per-rung prices. Rung probabilities are model-derived, not market-observed.
- Multiplicity: 18 asymmetry cells (BH) and 5 models x 2 folds (Holm, bootstrap p). No discovery survives either correction.
- Intermediate files: `fbq189_games_clean.csv` (game table, ~240 KB). No predictions dumps written.

## 8. Artifacts

- `research/freebuff_runs/fbq189_nba_fav_dog_alt_spread_asymmetry.py` (analysis script, reproducible, seed 189, B=2000)
- `research/freebuff_runs/fbq189_nba_fav_dog_alt_spread_asymmetry.json` (all metrics, fits, CIs, BH/Holm values)
- `research/freebuff_runs/fbq189_games_clean.csv` (derived game table)
- `research/freebuff_runs/fbq189_nba_fav_dog_alt_spread_asymmetry.md` (this report)
