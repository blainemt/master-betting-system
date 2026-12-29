# R3 PREREG — factor coefficients conditional on the Kalshi ask, NBA/NHL main lines 2025-26 (paper only)

Written Dec 2 2026 ~10:55 PM PT and committed BEFORE R1 or R3 scoring (R1 candles still downloading; nothing scored).
Extends tonight's leads (CBB rest/form/travel; pace/blowout/home/b2b feature cells) to NBA/NHL main lines on the FRESH
R1 sample (`r1_kx_mainlines_2526_nba/nhl`, same rows, quotes, filters and frozen split as R1 PREREG: train < 2026-01-15, test >= 2026-01-15).
Pre-registered jointly with R1 so neither round is a post-closure variant. Looks are registered under the same sample ids.

## Rows
YES sides only (NO = mirror at 1 - bid; using both would double-count the same information).
Factors from research/gamelines_rebuild_2026_11_04/*_walkforward_games.parquet (computed only from earlier games):
- rest_diff = rest(team) - rest(opponent), cap 4 (rest 1 = back-to-back).
- b2b_diff = 1[team rest==1] - 1[opp rest==1].
- home = 1 if the YES team is at home.
- TOTAL (over) only: b2b_count = number of teams on a back-to-back; abs_margin = |model expected margin| (blowout risk, points/goals);
  pace_z = standardized predicted_pace (NBA only; NHL pace is constant in the file).
## Cells (17)
NBA, NHL x {ML, SPREAD} x {rest_diff, b2b_diff, home} = 12; NBA TOTAL x {b2b_count, abs_margin, pace_z} = 3; NHL TOTAL x {b2b_count, abs_margin} = 2.
## Model per cell (fit on TRAIN only)
Base: y ~ a + b*logit(ask). Factor: y ~ a + b*logit(ask) + g*factor. Logistic, unpenalized.
## Statistics per cell (4 x 17 = 68, Holm across all 68)
1. g with 95% CI from 2000 game-bootstrap refits on TRAIN (seed 20261203).
2. TEST dBrier (factor minus base), game-clustered CI.
3. TEST dLogloss (factor minus base).
4. Edge vs ask on TEST: sides where factor p - ask - 0.07a(1-a) > 0; mean fee-adjusted r (cents/$1) with CI. If none, n=0.
## Decision
"Real and unpriced" only if g's CI excludes 0 AND both test deltas' Holm-adjusted CIs are below 0 AND edge r > 0 with CI excluding 0.
Historical season: at most a forward-test candidate; nothing promoted.
