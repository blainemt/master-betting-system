# FBQ-286 — Physical environment & script regimes across NBA, NHL and NFL mid-band/tail props

**Verdict: NO EDGE** (generated 2026-12-23T12:00:30+00:00).

Research only. No SQLite/database was opened. Inputs were the verified derived parquet files in `research/freebuff_runs/`. No bets, no trading APIs, no live records modified, no secrets read, no git push.

## Bottom line

- **EDGE gate not met.** No sport × environment-regime × band cell has positive post-fee taker ROI with a date- and game-clustered 95% CI above zero and BH q ≤ 0.05 in both F1 and F2. All estimable NBA high-tail-NO and mid-band cells have negative taker ROI in F1 and F2.
- **DEPLOYABLE FIX gate not met against the market-only baseline.** When the market-only baseline is a logistic recalibration of `logit(fair)` fitted on training seasons, the environment model does not cut OOS log-loss and Brier in both folds (BH q ≤ 0.05): 2 cells pass in F1 only (NBA mid-band heavy underdog; NHL mid-band heavy favorite), and 0 cells pass in F2.
- **Against the raw frozen market prior** (no recalibration), 3 NBA high-tail-NO cells pass both folds (`games_in_4d_ge3`, `neutral_script`, `rest_disadv`) with tiny log-loss gains (~0.0024–0.0045) and Brier gains (~0.0003–0.0007). This is a general high-tail-NO calibration bias (market mean 0.923 vs hit rate 0.902), not environment-specific signal: a market-only recalibration absorbs it and the environment terms add nothing.
- **NO EDGE condition met**: books already fully price these physical/script regimes across the tested NBA/NHL/NFL bands; no regime yields tradeable post-fee taker edge.

## Data and fixed split

- Panel: **880,262** legs (NBA/NHL/NFL; NCAAB excluded). Rows by sport and season:

| sport | season | rows |
|---|---|---:|
| NBA | 2023-24 | 247,704 |
| NBA | 2024-25 | 267,500 |
| NBA | 2025-26 | 255,624 |
| NBA | 2026-27-Dec | 7,280 |
| NFL | 2023-24 | 25,258 |
| NFL | 2024-25 | 27,136 |
| NFL | 2025-26 | 29,168 |
| NHL | 2023-24 | 7,962 |
| NHL | 2024-25 | 6,016 |
| NHL | 2025-26 | 6,124 |
| NHL | 2026-27-Dec | 490 |

| sport | season | band | rows |
|---|---|---|---:|
| NBA | 2023-24 | high_tail_NO | 65,352 |
| NBA | 2023-24 | mid_band | 76,356 |
| NBA | 2024-25 | high_tail_NO | 70,704 |
| NBA | 2024-25 | mid_band | 81,051 |
| NBA | 2025-26 | high_tail_NO | 66,955 |
| NBA | 2025-26 | mid_band | 77,781 |
| NBA | 2026-27-Dec | high_tail_NO | 2,611 |
| NBA | 2026-27-Dec | mid_band | 235 |
| NFL | 2023-24 | mid_band | 21,100 |
| NFL | 2024-25 | high_tail_NO | 13 |
| NFL | 2024-25 | mid_band | 23,198 |
| NFL | 2025-26 | high_tail_NO | 3 |
| NFL | 2025-26 | mid_band | 28,754 |
| NHL | 2023-24 | high_tail_NO | 253 |
| NHL | 2023-24 | mid_band | 6,452 |
| NHL | 2024-25 | high_tail_NO | 2 |
| NHL | 2024-25 | mid_band | 5,664 |
| NHL | 2025-26 | mid_band | 5,682 |
| NHL | 2026-27-Dec | high_tail_NO | 273 |
| NHL | 2026-27-Dec | mid_band | 29 |

- Band rule: high_tail_NO = side NO and market fair >= 0.85; mid_band = fair in [0.35, 0.65] (both sides).
- Fixed walk-forward folds: F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26; F3 zero-refit Dec 2026 (F2 model applied, no refit). Nov 28-29 excluded in every season. All fold checks show chronological order and **0 gid overlap**:

| fold | sport | train n | test n | train max date | test min date | overlap |
|---|---|---:|---:|---|---|---:|
| F1 | NBA | 227,873 | 246,890 | 2024-04-14 | 2024-10-22 | 0 |
| F1 | NHL | 7,940 | 6,016 | 2024-04-18 | 2024-10-04 | 0 |
| F1 | NFL | 25,258 | 27,135 | 2024-01-07 | 2024-09-05 | 0 |
| F2 | NBA | 474,763 | 235,892 | 2025-04-13 | 2025-10-21 | 0 |
| F2 | NHL | 13,956 | 6,124 | 2025-04-17 | 2025-10-07 | 0 |
| F2 | NFL | 52,393 | 29,168 | 2025-01-05 | 2025-09-04 | 0 |

## Environment regimes (strictly pregame)

Computed from historical game dates, team venue locations and pregame market/total data only:

- `is_b2b`: team played previous day (0 rest days).
- `games_in_4d_ge3`: 3+ games in 4 days.
- `road_b2b`: back-to-back on the road.
- `altitude_venue`: game at altitude venue (DEN/UTAH; NHL COL/UTA; NFL DEN).
- `tz_east_ge2`: 2+ timezone eastward travel.
- `rest_disadv`: rest_diff = team_rest - opp_rest <= -1.
- `heavy_favorite`: team spread <= -8.5 (NHL moneyline proxy >= 0.65).
- `neutral_script`: |team spread| < 4.5 (NHL moneyline proxy 0.45-0.55).
- `heavy_underdog`: team spread >= +8.5 (NHL moneyline proxy <= 0.35).

- Schedule features (`is_b2b`, `games_in_4d_ge3`, `rest_diff`) are built from each team's game dates (prior games only; current game counted for 3-in-4). `is_road_b2b = is_b2b & away`. `altitude_venue` = home team in {DEN, UTAH} (NBA), {COL, UTA} (NHL), {DEN} (NFL). `tz_east_ge2` = away game and venue timezone minus team home timezone ≥ 2 hours east.
- Favorite script: NBA uses pregame `spread_proxy_home` converted to team spread (negative = favored); NFL uses pregame `team_spread`; NHL uses pregame close moneyline win probability as a proxy (≥ 0.65 heavy favorite, ≤ 0.35 heavy underdog, 0.45–0.55 neutral) because no pregame NHL spread is in the panel.

## Models

- **A (frozen market prior):** prediction = market fair probability of the side held (no fitting).
- **B (market-only baseline, primary gate):** logistic recalibration y ~ 1 + logit(fair) fitted on training seasons only.
- **C (environment model):** logistic y ~ 1 + logit(fair) + 9 environment indicators + 9 env x centered logit(fair) terms, fitted on training seasons only.
- Every model is fitted per sport on training seasons only. C vs B isolates environment features beyond market-only recalibration. Multiplicity: BH and Holm within each fold across all eligible sport × regime × band cells (F1 29 eligible cells, F2 27, F3 0). Bootstrap B=1000 over date and gid clusters; p-values use the larger of date/gid one-sided p-values. Exact Kalshi taker fee `ceil(0.07·p·(1−p)·100)/100` per one-contract ROI; maker stress fee `ceil(0.0175·p·(1−p)·100)/100` reported for reference.

## Calibration and ROI by sport × band (pooled over regimes)

| fold | sport | band | n | frozen log-loss | market log-loss | env log-loss | ΔLL vs market | ΔBrier vs market | taker ROI |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | NBA | high_tail_NO | 51,560 | 0.30729 | 0.30484 | 0.30489 | -0.00004 | -0.00000 | -3.00% |
| F1 | NBA | mid_band | 81,051 | 0.67936 | 0.67957 | 0.67958 | -0.00001 | -0.00000 | -6.77% |
| F1 | NHL | mid_band | 5,664 | 0.68558 | 0.68626 | 0.68604 | +0.00022 | +0.00011 | -9.58% |
| F1 | NFL | mid_band | 23,198 | 0.68893 | 0.68903 | 0.68899 | +0.00004 | +0.00002 | -9.54% |
| F2 | NBA | high_tail_NO | 48,657 | 0.30987 | 0.30765 | 0.30769 | -0.00004 | +0.00000 | -3.01% |
| F2 | NBA | mid_band | 77,781 | 0.67901 | 0.67918 | 0.67921 | -0.00003 | -0.00002 | -6.63% |
| F2 | NHL | mid_band | 5,682 | 0.67960 | 0.67960 | 0.67947 | +0.00013 | +0.00007 | -9.64% |
| F2 | NFL | mid_band | 28,754 | 0.68965 | 0.68969 | 0.68973 | -0.00005 | -0.00002 | -9.60% |
| F3 | NBA | high_tail_NO | 2,580 | 0.32840 | 0.32696 | 0.32728 | -0.00032 | -0.00001 | -2.38% |
| F3 | NBA | mid_band | 235 | 0.64534 | 0.64542 | 0.64546 | -0.00004 | -0.00002 | +3.52% |
| F3 | NHL | high_tail_NO | 273 | 0.36330 | 0.36526 | 0.36614 | -0.00088 | -0.00046 | -2.61% |
| F3 | NHL | mid_band | 29 | 0.66853 | 0.66827 | 0.66754 | +0.00073 | +0.00032 | +9.26% |

Pooled deltas vs the market-only baseline are essentially zero in both F1 and F2. The only positive pooled ΔLL-vs-market is NHL mid-band F2 (+0.00013) with n=5,682. High-tail-NO taker ROI is about −3.0%/bet and mid-band taker ROI about −6.6% (NBA), −9.6% (NHL), −9.5% (NFL) in both folds.

## Environment-model cells vs market-only baseline

- **F1:** 29 eligible cells tested; 2 with BH q ≤ 0.05 for log-loss improvement vs market-only baseline.
  - NBA mid_band heavy_underdog: n=16,564, ΔLL vs market +0.00012 (CI [+0.00005, +0.00021]), ΔBrier +0.00006, q_bh_ll=0.0290, taker ROI -7.45%.
  - NHL mid_band heavy_favorite: n=526, ΔLL vs market +0.00567 (CI [+0.00197, +0.00980]), ΔBrier +0.00273, q_bh_ll=0.0290, taker ROI -9.55%.
- **F2:** 27 eligible cells tested; 0 with BH q ≤ 0.05 for log-loss improvement vs market-only baseline.

The two F1 pass cells do not replicate in F2, so the two-fold DEPLOYABLE FIX gate is not met.

## Regime-cell taker ROI (F1 and F2)

| fold | sport | band | regime | n | mean fair | hit rate | taker ROI | date 95% CI | gid 95% CI | BH q |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|
| F1 | NBA | high_tail_NO | heavy_favorite | 11,262 | 0.9242 | 0.9118 | -2.39% | [-3.24%, -1.55%] | [-3.26%, -1.52%] | 1.000 |
| F1 | NBA | high_tail_NO | tz_east_ge2 | 4,731 | 0.9240 | 0.9076 | -2.82% | [-4.22%, -1.34%] | [-4.16%, -1.48%] | 1.000 |
| F1 | NBA | high_tail_NO | is_b2b | 4,532 | 0.9241 | 0.9069 | -2.91% | [-4.34%, -1.46%] | [-4.47%, -1.54%] | 1.000 |
| F1 | NBA | high_tail_NO | neutral_script | 17,638 | 0.9237 | 0.9039 | -3.19% | [-3.83%, -2.56%] | [-3.88%, -2.53%] | 1.000 |
| F1 | NBA | high_tail_NO | rest_disadv | 21,287 | 0.9238 | 0.9035 | -3.25% | [-3.95%, -2.59%] | [-3.85%, -2.63%] | 1.000 |
| F1 | NBA | high_tail_NO | road_b2b | 2,481 | 0.9244 | 0.9021 | -3.46% | [-5.92%, -1.21%] | [-5.90%, -1.23%] | 1.000 |
| F2 | NBA | high_tail_NO | tz_east_ge2 | 4,448 | 0.9234 | 0.9175 | -1.70% | [-2.97%, -0.53%] | [-3.18%, -0.33%] | 1.000 |
| F2 | NBA | high_tail_NO | heavy_underdog | 8,377 | 0.9232 | 0.9077 | -2.73% | [-3.71%, -1.60%] | [-3.79%, -1.71%] | 1.000 |
| F2 | NBA | high_tail_NO | heavy_favorite | 9,332 | 0.9236 | 0.9065 | -2.91% | [-3.74%, -2.05%] | [-3.78%, -2.00%] | 1.000 |
| F2 | NBA | high_tail_NO | neutral_script | 18,457 | 0.9232 | 0.9060 | -2.91% | [-3.64%, -2.22%] | [-3.67%, -2.20%] | 1.000 |
| F2 | NBA | high_tail_NO | road_b2b | 2,209 | 0.9228 | 0.9018 | -3.33% | [-5.35%, -1.31%] | [-5.73%, -1.30%] | 1.000 |
| F2 | NBA | high_tail_NO | rest_disadv | 19,765 | 0.9234 | 0.9006 | -3.51% | [-4.22%, -2.78%] | [-4.31%, -2.82%] | 1.000 |

- No eligible cell has a positive taker ROI CI in both folds. Every positive-ROI cell in the panel has n < 50 (NHL/NFL tail cells with 1–9 legs) or is an F3 cell with small n and wide CIs; none is eligible.
- Positive-ROI edge bets from the environment model (`p_env > ask + fee`) also fail to produce a durable trade: high-tail and mid-band cells are dominated by negative ROI and never survive clustered CIs in both folds.

## F3 zero-refit Dec 2026 check

- F3 Dec 2026 rows: NBA high-tail-NO n=2,580, NBA mid-band n=235, NHL high-tail-NO n=273, NHL mid-band n=29. NFL has no Dec 2026 forward legs.
- Zero-refit (F2 model) pooled ΔLL vs market-only baseline: NBA high-tail −0.00032, NBA mid −0.00004, NHL high-tail −0.00088, NHL mid +0.00073; taker ROI NBA high-tail −2.38%, NBA mid +3.52% (n=235), NHL high-tail −2.61%, NHL mid +9.26% (n=29). All F3 regime cells have n_dates < 10 / n < 50, so none are eligible for BH inference; F3 is a secondary sanity check only. No F3 cell has a positive CI-supported edge.

## Gates and verdict

- **EDGE:** met = False. Candidates passing two folds: 0.
- **DEPLOYABLE FIX:** met = False against market-only baseline B. Cells passing both log-loss and Brier vs B in both folds: 0. Cells passing vs raw frozen prior A (not the primary market-only baseline): 3 (NBA high-tail-NO `games_in_4d_ge3`, `neutral_script`, `rest_disadv`; gains are tail recalibration, absorbed by market-only recalibration and not accompanied by positive ROI).
- **NO EDGE:** met. No regime has persistent post-fee taker ROI, and environment features do not add calibration beyond a market-only recalibration in both folds.
- **Verdict: NO EDGE.**

## Limitations

- High-tail NO (fair >= 0.85) sample is almost entirely NBA; NHL 2024-25/2025-26 and NFL have only a handful of legs in that band, so NHL/NFL high-tail cells are not estimable.
- NHL favorite_script uses pregame moneyline close probability as a proxy (>=0.65 heavy favorite, <=0.35 heavy underdog, 0.45-0.55 neutral) because no pregame spread is present in the verified NHL parlay panel; NBA/NFL use pregame spread (<= -8.5 / >= +8.5 / |spread|<4.5).
- F3 Dec 2026 has no pregame spread for forward legs, so script-regime features are unavailable (set to 0 reference) for F3; F3 is a zero-refit sanity check only.
- NBA F3 schedule information from fs_parlay_forward_legs starts Dec 1 2026, so rest/b2b indicators for each team's first December game are neutral/missing; F3 is secondary only.
- Environment features are team-level and do not model player-level minutes shocks, injuries, or late scratches.
- Taker ROI uses stored ask/implied quotes plus the exact Kalshi taker fee on one contract; it is not an order-book fill model. Maker stress ROI uses the exact 0.0175 maker stress fee for reference only.
- No SQLite/database was opened; all inputs were verified derived parquet files. Nov 28-29 excluded; folds use disjoint seasons and zero gid overlap.

## Artifacts

- `fbq286_build_panel.py` — causal schedule/venue/travel/script feature build (read-only parquet inputs).
- `fbq286_analysis.py` — walk-forward models, clustered bootstraps (B=1000), BH/Holm, ROI gates, F3 zero-refit.
- `fbq286_report.py` — renders this Markdown and the 5-line summary from the JSON.
- `fbq286_fatigue_travel_altitude_favorite_underdog_environment_regimes.json` — all metrics, cells, CIs, multiplicity.
- Intermediate `fbq286_work/panel.parquet` and prediction dumps were deleted after evaluation per disk hygiene; no raw prediction CSV/parquet dumps remain.

