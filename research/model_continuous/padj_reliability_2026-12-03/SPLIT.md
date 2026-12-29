# SPLIT — p_adj reliability table (written before scoring)

Paper only. Model Researcher, 2026-12-03, America/Los_Angeles.

This file records the date split and analysis plan **before** any train-bin map or test scores are computed.

## Question

Today's floor-test tickets are gated on `p_adj` (per-family shrunk served model p) but labeled `cal_ge_floor`. Does realized hit rate on NBA/NHL k_legs track `p_adj` or the Kalshi side ask? What floor on `p_adj` (or ask) would reach 80% realized?

Governing comparison rule from LEGS_FINDINGS_DEC03 / risk item 9: a leg passes only if `min(cal, ask) >= 0.80` AND `ask >= 0.825`. Here `cal` is taken to be `p_adj`, because that is the number the Dec 3 builder actually gates on.

## Source

- Primary: `research/mass_search/data/k_legs.parquet` (settled paper-trial legs; unique `(ticker, side)`; `y` in {0,1} only — voids already excluded by the builder).
- `p_adj` is not stored on k_legs. It is computed with the production shrink in `research/live_snipe/dec03_hp/shrink.py` (`p_adj = (hit/mean_model_p) * served model_p`, multipliers from `research/model_continuous/reliability_075_095_2026-12-02/shrink_factors.csv`).
- `ask` in k_legs is already the **side** ask (YES ask for YES legs, NO ask for NO legs). Complementary YES+NO asks typically sum to about 1.02 (the spread). This is **not** the ticket `ask_at_place` bug in which some NO legs stored the YES quote. No `1-ask` correction will be applied. Wide complementary sums (YES+NO > 1.10) will be counted and flagged, not dropped.
- Ask in this file never exceeds 0.90 (982 legs sit at exactly 0.90). There is no `.90+` ask tail here.
- Served `model_p` is missing (NaN) when raw p ≤ 0.05 or ≥ 0.95; those rows have no `p_adj` and are excluded.
- Saturated raw rows (`model_p_raw ≥ 0.999` or `≤ 0.001`) are also excluded, matching the prior reliability study.
- Universe: NBA and NHL only. NFL is out of scope.

## Date split (held out by date)

- **TRAIN (fit the bin map only):** Pacific slate dates `2026-11-06` through `2026-11-22` inclusive.
- **TEST (score only; no refitting):** Pacific slate dates `2026-11-23` through `2026-12-02` inclusive.

Dates with no NBA/NHL k_legs rows in the TRAIN window (not used, not backfilled): 2026-11-07, 2026-11-08, 2026-11-09, 2026-11-16.

**Coverage hole, recorded before scoring:** `k_legs.parquet` ends on `2026-11-29`. The overnight Dec 1–2 forward file (`research/model_continuous/overnight_2026-12-02/r2_forward_dec01_02/sides.parquet`) has settled ask and `y` for 2026-11-30 through 2026-12-02 but **no** `model_p` / `p_adj`. The Nov 30 paper-trial folder has Exp 43 substitute grades with 0 model_p. Those three dates therefore cannot enter this reliability table. TEST will be scored on whatever NBA/NHL k_legs dates actually exist in 2026-11-23 through 2026-11-29 (2026-11-26 has no NBA/NHL rows, only NFL).

## What is fit on TRAIN, and only on TRAIN

For each league, and for each `p_adj` bin (and by side where the cell is large enough):

- n, n_games, n_days
- mean `p_adj`, mean ask, realized hit rate
- hit − mean `p_adj` and hit − mean ask, in percentage points
- game-clustered bootstrap 95% CIs (2000 draws, seed 20261203, cluster = `game`)

That table is the **bin map**. TEST scores use the same bins and the same TRAIN-derived mapped rate (TRAIN hit in that bin) as a frozen prediction; TEST hit rates and CIs are not used to revise the map.

`p_adj` itself uses the already-shipped production shrink (fit on Nov 6–27 in the Dec 2 reliability study). That window overlaps TEST dates Nov 23–27. This contamination will be disclosed in the report and is not hidden by the split. A robustness check will recompute shrink multipliers from TRAIN dates only and rescore TEST; that check is descriptive and is not the primary floor number.

## Bins

Right-open unless noted: `[0.70,0.75)`, `[0.75,0.80)`, `[0.80,0.85)`, `[0.85,0.90)`, `[0.90,0.95)`, `[0.95, ∞)`, plus pooled `>=0.80` and `>=0.70`.

Fine bins with `n_games < 30` are labelled THIN. Side splits (YES/NO) are reported where `n` allows (same THIN rule).

## Floor scan (TEST only for the recommendation)

On TEST, for a grid of thresholds, report realized hit, n, n_games, and the game-clustered 95% CI of the hit rate, for:

- `p_adj >= t`
- `ask >= t`
- the governing rule `min(p_adj, ask) >= 0.80 AND ask >= 0.825`

The recommended floor is the smallest t on TEST where the hit **point estimate** is at least 0.80, with the CI shown so a reader can see whether 0.80 is inside the interval. A stricter “CI lower bound ≥ 0.80” threshold is reported alongside but is not required to name a floor. No production change and no promotion.

## Out of scope

No live DBs or daemons. No tickets placed. No LOOK_LEDGER registration in this pass (the k_legs Nov 6–27 window is already an exposed sample from the Dec 2 served-`model_p` reliability study). NCAAB and NFL are not scored here.
