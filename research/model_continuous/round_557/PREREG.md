# Round 557 pre-registration — full-season multi-season walk-forward test of NBA player workload / return-from-absence context on closing no-vig main-line prop probabilities

**Written:** 2026-12-27 ~08:55 PT, before scoring any outcome metric with the factors.
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward factor test. CURRENT 9 and CURRENT 10 remain OPEN / WAITING (no unioned historical-tier ledger; no eligible live-clock capture). P1 locked BLOCKED (not picked); P2 DONE/BLOCKED; P3–P5 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round (round-557 inventory at 08:25 PT: 0 unscored YES candidates on every settled PT date 2026-12-18..2026-12-26; Dec 27 has 1,159 unscored YES candidates / 28 games and Dec 28 has 21, all unplayed at 08:25 PT; `research/forward_tracker/results.jsonl` still ends `26DEC25`). The remaining OPEN Scout leads are not scoreable yet (#225 lacks an authenticated prequote main-spread source; #397/#398/#399/#400 need post-Dec-23/24/25/26 game counts not yet reached; #233/#235/#236 need a prospectively frozen cohort; the copula-vs-joint-quote leads need a real joint/SGP quote panel that is not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice).

## Hypothesis and prior-exposure disclosure

**Genuinely new factors (Blaine focus list: fatigue / minutes load; injury-return minutes restriction).**
The closing no-vig main-line over probability on NBA player props may be miscalibrated in two
player-state situations that the season-rolling summary features do not capture:

1. **Return from a multi-game absence (`first_back`).** A player's first game back after missing
   >= 3 team games is often a minutes-restriction game. If the closing prop price is set closer to
   the player's normal role than to a restricted-minute game, the over probability is too high
   relative to the realized stat distribution. Two-sided: a negative residual slope of `first_back`
   on `y = over` is the mechanism; a positive slope goes the other way.
2. **Recent minutes workload (`min_last7`).** Total minutes the player played in the 7 days before
   this game (strictly prior games). A heavy recent load (or, symmetrically, a light recent load
   that signals a changed role not yet in the season averages) may leave a residual calibration
   error in the closing over probability. Two-sided.

**Factor construction (from `data/nba_factors/player_features.pkl`, one row per player-game played,
built by `models/nba_situ/features.py`; verified at source lines 355–372):**
1. `first_back = ((missed_before >= 3) & (team games played so far this season >= 3))`, where
   `missed_before = tgi − previous tgi for the player on the same team/season − 1` (team games
   missed immediately before this one, strictly prior).
2. `min_last7` = sum of the player's minutes in strictly earlier games dated within 7 days before
   this game (`features.py` lines 360–366 loops over `d_[:i], m_[:i]` only).

Both are strictly prior to the target game. Verified: `min_last7` correlation with the current
game's own minutes 0.632, `first_back` mean current minutes 13.10 vs 22.90 for `first_back=0`
(consistent with a pregame minutes-restriction proxy, not current-game leakage); `first_back`
1.30% of panel rows (962 / 73,943), `min_last7` complete on all rows.

**Prior exposure:** the `fs_nba_base.parquet` closing bookmaker-close-proxy panel was already used by
rounds 533 (GBDT residual challenger, worse), 536 (NB count decomposition, null), 541–548 (copula
dependence), 552 (scalar over-bias logit shift, NBA shape only), and 556 (blowout context, null).
`first_back` and `min_last7` were **not** among round 533's 78 GBDT feature columns and are not in
`fs_nba_base.parquet`. In the wider repo, `player_features.pkl` return/workload proxies were used in
freebuff runs `fbq701` / `fbq717` / `fbq762` on selected Kalshi leg panels (not this full-season
closing no-vig panel and not this contrast). No real-Kalshi ask is used here: the comparator is the
closing no-vig bookmaker consensus (bookmaker-close proxy), so this is a calibration-shape test,
not an edge over an executable price. 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions
expected.

## Design (frozen)

- **Data:** all main-line half-integer rows of `fs_nba_base.parquet` with finite `line`,
  `0 < nv_over < 1`, `actual` present, `over == (actual > line)`, no duplicate
  `(gid, pid, market)` — 73,943 rows / 1,297 games / seasons 2023-24, 2024-25, 2025-26
  (re-verified in extraction), left-joined on `(gid, pid)` to `player_features.pkl`; coverage
  100% for `first_back` and `min_last7`; 0 NaNs.
- **Baseline (both models same training rows):** logistic regression `y ~ 1 + logit(nv_over) + line`,
  fitted by maximum likelihood on training seasons only.
- **Challenger:** same baseline plus the standardized new factor(s) (z-scored using training-season
  mean and sd only), fitted by maximum likelihood on training seasons only. One coefficient per
  factor per fold; no refit on test rows; no clipping, no hyperparameter search.
- **Folds (chronological):**
  - Fold 1: train `2023-24` → test `2024-25`.
  - Fold 2: train `2023-24` + `2024-25` → test `2025-26`.
  - Pooled test rows = both test folds combined (same rows for baseline and challenger). Each test
    row is scored by the model fitted on its own training seasons. Expected 49,231 test rows /
    874 games.
- **Primary metric:** paired test-row Brier difference `ΔBrier = Brier(challenger) − Brier(baseline)`
  on `y = over`. Negative = challenger better.
- **Secondary:** paired test-row log-loss difference; per-fold ΔBrier sign; training coefficient sign
  and magnitude; descriptive `first_back` subgroup and `min_last7` tercile realized over rates on
  test rows (not a registered look).

## Registered looks (3; sample id `nba_workload_return_prop_fs_wf_2023_2026`, 3 looks, closed)

Capacity checked before scoring: `look_ledger.look_count('nba_workload_return_prop_fs_wf_2023_2026')`
= **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. **`look1_first_back`** — baseline + `z(first_back)`; pooled test ΔBrier vs baseline.
2. **`look2_min_last7`** — baseline + `z(min_last7)`; pooled test ΔBrier vs baseline.
3. **`look3_both`** — baseline + `z(first_back)` + `z(min_last7)`; pooled test ΔBrier vs baseline.

- **Uncertainty:** game-clustered bootstrap on `gid` (resample games with replacement, 2,000
  replicates, seed `20261227`), 95% percentile CI for each look; two-sided bootstrap p
  `= 2*min( (1+ #{Δ*>=0})/(B+1), (1+ #{Δ*<=0})/(B+1) )`; Holm adjustment across the 3 looks at
  α = 0.05.
- **Paper-only shape criterion for a "shape" claim:** a look must have (a) CI excluding 0,
  (b) Holm-adjusted p < 0.05, (c) the same sign of ΔBrier in both folds, and (d) negative ΔBrier
  (challenger better).
- **No promotion** regardless of outcome: this is a bookmaker-close-proxy calibration test, not a
  real-Kalshi or executable-price test. Any positive result is a paper-only lead for a later
  frozen test against real Kalshi asks on a fresh cohort.
- **Leakage guard:** factor columns must be strictly-prior; assert no NaNs, no inf; assert the
  challenger and baseline are scored on the identical row set; assert test-row count matches
  expected fold sizes; assert model convergence for every fit.
- **Verification:** an independent local `verify_round557.py` re-checks counts, fold sizes,
  factor means, Brier/log-loss arithmetic from saved predictions, CI/Holm recomputation, and
  flag=0 leakage. All checks must PASS.
- **Off-box compute (CoS-108):** extraction is a light read-only merge (no model fit, no bootstrap)
  written to `research/model_continuous/round_557/nba_workload_panel.csv`; the walk-forward fit and
  bootstrap run on Agent37 via `research/model_researcher/cos108_offload.sh`.

## Outcome metric expected counts (preflight, outcome-free)

- Panel rows 73,943 / 1,297 games; test rows expected 49,231 / 874 games
  (fold 1: 2024-25 rows; fold 2: 2025-26 rows).
- `first_back`: 962 positive rows / 73,943 (1.30%; ~660 in test seasons); mean current minutes
  13.10 vs 22.90.
- `min_last7`: min 0.0, median 61.0, max 180.0 (strictly prior 7-day minutes sum).
