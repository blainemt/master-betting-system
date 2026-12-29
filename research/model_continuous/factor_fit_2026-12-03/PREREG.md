# PREREG — NHL opposing-starter save percentage × team back-to-back, as one coefficient on log-odds (paper only)

Written Dec 3 2026 ~9:40 AM PT and committed BEFORE scoring. Nothing in this folder has been scored against Kalshi hits or asks.

Backlog item: **B-INJ-02** (confirmed starting goalie / backup) × **B-TRAV-02** (back-to-backs). This is not a re-slice of R3's rest / b2b / home / pace / blowout main-line cells (those samples are closed). It is a new pregame factor: the walk-forward quality of the *opposing starting goalie*, interacted with whether that *team* is on a back-to-back, scored on player goal and assist YES sides vs the historical Kalshi ask.

## Sample
See `SPLIT.md`. Sample id `ff03_nhl_opp_svz_b2b_r5`. Quotes come from the existing R5 cache only.

## Factor (one number, computed from earlier games only)
For a YES player-goal or player-assist market on team T vs opponent Opp:

1. The opposing starter is the unique `(gid, Opp)` row in `research/analysis/nhl_goalies.pkl` (one goalie per team-game in that file). Join on official game date and team code (Kalshi/ESPN aliases: TB→TBL, NJ→NJD, SJ→SJS, LA→LAK). This treats the box-score primary goalie as the pregame confirmed starter (standard historical stand-in; no pregame confirmation feed is on disk).
2. Walk-forward shrunk save percentage, using only that goalie's appearances with date strictly before this game (2024-25 and later, as present in the file):

   `sv_prior = (prior_saves + 90.5) / (prior_SA + 100)`

   The 90.5/100 pseudo-counts are fixed constants (center at 0.905), not estimated on this sample.
3. `sv_z = (sv_prior - 0.905) / 0.025` (fixed scale; 0.025 is a conventional SV% standard deviation, not estimated here).
4. `team_b2b = 1` if Opp's previous game in the goalie file is exactly one day earlier, else 0 (first team-game of a season: 0). In this file, `rest` equals team rest (one row per team-game), so `rest == 1` is the same indicator; the schedule lag is the definition.
5. **Factor `f = sv_z * team_b2b`**. When the opposing team is not on a back-to-back, `f = 0`. When it is, `f` is the walk-forward quality of whoever starts that night (a tired #1 and a backup therefore get different values).

No other covariates are added. No peeking at test hits, asks-vs-hits, or coefficient signs was used to choose this definition.

## Model (fit on TRAIN only)
- Base: `y ~ a + b * logit(ask)` (logistic, unpenalized IRLS, same helper as overnight `common.py`).
- Factor: `y ~ a + b * logit(ask) + g * f`.
- `y` is the YES settlement (1 if the Kalshi result is yes). `ask` is the last pre-start yes-ask.

## Statistics (TEST unless noted; game-clustered percentile bootstrap, 2000 draws, seed 20261203)
Cluster = R5 game id (`event` suffix, e.g. `26JAN03BUFCBJ`). Fee convention: `r = y - ask - 0.07 * ask * (1 - ask)`. Holm adjustment across the four tests below (one family).

1. `g`, with 95% CI from 2000 game-bootstrap refits on **TRAIN**. Two-sided p from the bootstrap SE (same convention as R3).
2. TEST dBrier = `Brier(p_factor) - Brier(ask)` on all TEST sides (negative means the factor model beats the ask on Brier).
3. TEST hit minus ask (percentage points) on the **value slice**: sides where `p_factor - ask - fee(ask) > 0`. If the slice is empty, n=0 and the test is recorded as non-evidence (p=1).
4. TEST fee-adjusted return `r` (cents per $1) on that same value slice.

dLogloss = `Logloss(p_factor) - Logloss(ask)` on all TEST sides is reported descriptively and is **not** in the Holm family.

## Decision / promotion
Promote nothing (paper only; historical season at most a forward-test candidate) unless **all** of the following hold: the value-slice hit-minus-ask CI is entirely above 0, the value-slice fee-adjusted `r` CI is entirely above 0, both of those Holm-adjusted p-values are < 0.05, and TEST dBrier's CI is entirely below 0. Otherwise the result is **null**. A significant `g` alone is not enough.

## What this is not
Not a new look on closed samples `r1_kx_mainlines_2526_nhl`, `r4_kx_props_2526`, or other 3+ look samples. Not an R5 calibration variant (R5 had no model p). Join failures and pre-filter drops are counted in the report, not imputed.
