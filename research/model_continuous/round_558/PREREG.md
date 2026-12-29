# Round 558 pre-registration — full-season multi-season walk-forward test of NBA three-point shot-luck / volume-stability context on closing no-vig main-line threes prop probabilities

**Written:** 2026-12-27 ~09:50 PT, before scoring any outcome metric with the factors.
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward factor test. CURRENT 9 remains OPEN / WAITING (no unioned historical-tier ledger exists in `data/` or `scripts/`; checked this round). CURRENT 10 remains OPEN / WAITING (no eligible live-clock capture: frozen clock audit at 0 eligible snapshots in 0 games and 0 timed asks; latest reliability refresh is 2026-12-18 with 0 newly scored sides; the Nov 29 holdout check stays WAITING with 0 held-out OOS). P1 is locked BLOCKED and not picked; P2 DONE/BLOCKED; P3–P6 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round (round-558 outcome-free inventory at ~09:45 PT, 548 quote-time-log snapshots, 17,743 valid YES ticker-sides >= 2026-12-18: **0 unscored YES candidates on every settled PT date 2026-12-18..2026-12-26**; 2026-12-27 has 1,190 unscored YES candidates / 28 games — NBA 644, NFL 413, NHL 133 — and 2026-12-28 has 21, all unplayed at 09:45 PT; `research/forward_tracker/results.jsonl` still ends `26DEC25`). All remaining OPEN Scout leads are not scoreable yet (#225 lacks an authenticated prequote main-spread source; #354/#355 and #233/#235/#236 need a prospectively frozen cohort; the copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice).

## Hypothesis and prior-exposure disclosure

**Genuinely new factors (Blaine focus list: hot streaks / recent form; shot luck on a scoring market).**
The closing no-vig main-line over probability on NBA threes props may leave a residual
calibration error when a player's recent three-point shooting (or three-point attempt volume)
differs from his longer-run profile:

1. **Shot luck / mean reversion (`three_luck`).** A player's last-10-game 3P% minus his padded
   long-run 3P%. If the closing over probability overreacts to a hot (or cold) recent streak,
   realized over rate is below (above) the closing probability at high (low) `three_luck`.
   Two-sided: the sign of the residual slope is not assumed.
2. **Three-point volume stability / role shift (`three_vol_ratio`).** Last-10-game 3PA per game
   divided by the prior-30-game mean 3PA per game. If the closing line lags a recent volume
   increase (decrease), the over probability is too low (high). Two-sided.

**Factor construction (from `data/nba_factors/player_features.pkl`, one row per player-game
played, built by `models/nba_situ/features.py`; verified at source definition lines ~320–335):**
1. `three_luck = p_3p10 − p_3p_long`, where `p_3p10` is 3PM/3PA over the player's **strictly
   prior** 10 games (`shift(1).rolling(10, min_periods=8)`, defined only with >= 20 prior 10-game
   3PA), and `p_3p_long = (prior career 3PM + 242*league_avg)/(prior career 3PA + 242)` (prior
   cumsum, Medvedovsky padding).
2. `three_vol_ratio = p_3pa10 / clip(p_3pa30, 0.5)`, where `p_3pa10 = prior-10-game 3PA/10` and
   `p_3pa30 = prior-30-game mean 3PA` (strictly prior, `min_periods=15`).

Both are strictly prior to the target game (all rolling/cumulative operations use `shift(1)`).
The raw closing probability and the factors come from disjoint sources; target-game columns
(`actual`, `over`, `hit_*`, `min_*`) are not extracted into the scoring panel.

**Prior exposure:** the `fs_nba_base.parquet` closing bookmaker-close-proxy panel was already used
by rounds 533 (GBDT residual challenger, worse), 536 (NB count decomposition, null), 541–548
(copula dependence), 552 (scalar over-bias logit shift, NBA shape only), 556 (blowout context,
null) and 557 (workload / return-from-absence, null). `three_luck` and `three_vol_ratio` were
**not** tested in any prior model_continuous round and are **not** in `fs_nba_base.parquet` nor in
round 533's 78 GBDT feature columns. No real-Kalshi ask is used here: the comparator is the
closing no-vig bookmaker consensus (bookmaker-close proxy), so this is a calibration-shape test,
not an edge over an executable price. 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions
expected.

## Design (frozen)

- **Data:** all main-line half-integer rows of `fs_nba_base.parquet` with finite `line`,
  `0 < nv_over < 1`, `actual` present, `over == (actual > line)`, no duplicate
  `(gid, pid, market)`; restricted to `market == player_threes` (17,255 rows before the factor
  common-support filter), left-joined on `(gid, pid)` to `player_features.pkl`; restricted to
  rows where **both** `three_luck` and `three_vol_ratio` are present (common support):
  **14,161 rows / 1,227 games** — 2023-24 3,994 rows / 354 games; 2024-25 5,186 / 438;
  2025-26 4,981 / 435. (Early 2023-24 games lack the prior-10/30-game history needed for the
  factors, which is why 2023-24 has fewer games than the full panel; disclosed and accepted.)
- **Baseline (both models same training rows):** logistic regression `y ~ 1 + logit(p_raw) + line`,
  fitted by maximum likelihood on training seasons only.
- **Challenger:** same baseline plus the standardized new factor(s) (z-scored using training-season
  mean and sd only), fitted by maximum likelihood on training seasons only. One coefficient per
  factor per fold; no refit on test rows; no clipping, no hyperparameter search.
- **Folds (chronological):**
  - Fold 1: train `2023-24` → test `2024-25`.
  - Fold 2: train `2023-24` + `2024-25` → test `2025-26`.
  - Pooled test rows = both test folds combined (same rows for baseline and challenger). Each test
    row is scored by the model fitted on its own training seasons.
    Expected **10,167 test rows / 873 games** (fold 1: 5,186 rows / 438 games; fold 2: 4,981 rows
    / 435 games).
- **Primary metric:** paired test-row Brier difference `ΔBrier = Brier(challenger) − Brier(baseline)`
  on `y = over`. Negative = challenger better.
- **Secondary:** paired test-row log-loss difference; per-fold ΔBrier sign; training coefficient
  sign and magnitude; descriptive `three_luck` and `three_vol_ratio` tercile realized over rates on
  test rows (not a registered look).

## Registered looks (3; sample id `nba_threes_shotluck_volume_fs_wf_2023_2026`, 3 looks, closed)

Capacity checked before scoring: `look_ledger.look_count('nba_threes_shotluck_volume_fs_wf_2023_2026')`
= **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. **`look1_three_luck`** — baseline + `z(three_luck)`; pooled test ΔBrier vs baseline.
2. **`look2_three_vol_ratio`** — baseline + `z(three_vol_ratio)`; pooled test ΔBrier vs baseline.
3. **`look3_both`** — baseline + `z(three_luck)` + `z(three_vol_ratio)`; pooled test ΔBrier vs
   baseline.

- **Uncertainty:** game-clustered bootstrap on `gid` (resample games with replacement, 2,000
  replicates, seed `20261228`), 95% percentile CI for each look; two-sided bootstrap p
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
  expected fold sizes; assert model convergence for every fit; sanity-check `|corr(factor, y)| < 0.25`.
- **Verification:** an independent local `verify_round558.py` re-checks counts, fold sizes, factor
  means, Brier/log-loss arithmetic from saved predictions, CI/Holm recomputation, and leakage
  guards. All checks must PASS.
- **Off-box compute (CoS-108):** extraction is a light read-only merge (no model fit, no bootstrap)
  written to `research/model_continuous/round_558/nba_threes_luck_panel.csv`; the walk-forward fit
  and bootstrap run on Agent37 via `research/model_researcher/cos108_offload.sh`.

## Outcome metric expected counts (preflight, outcome-free)

- Source main-line rows 73,943; threes rows 17,255; common-support panel rows **14,161 / 1,227
  games**; test rows expected **10,167 / 873 games**.
- `three_luck`: min −0.2954, median −0.00230, max 0.28638, sd 0.07036, mean −0.00251.
- `three_vol_ratio`: min 0.5156, median 1.01653, max 2.46429, sd 0.19117, mean 1.03851.
- Join coverage inside threes rows: `three_luck` 0.8497, `three_vol_ratio` 0.9207; common support
  0.8207 of threes rows.
