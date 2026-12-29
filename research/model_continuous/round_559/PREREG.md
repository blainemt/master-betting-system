# Round 559 pre-registration — full-season multi-season walk-forward test of NBA opponent defensive-matchup context on closing no-vig main-line prop probabilities

**Written:** 2026-12-27 ~10:45 PT, before scoring any outcome metric with the factors.
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward factor test. CURRENT 9 remains OPEN / WAITING (no unioned historical-tier ledger exists in `data/` or `scripts/`). CURRENT 10 remains OPEN / WAITING (no eligible live-clock capture; the Nov 29 holdout check stays WAITING with 0 held-out OOS). P1 is locked BLOCKED and not picked; P2 DONE/BLOCKED; P3–P5 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round: round-559 outcome-free inventory at ~10:35 PT (549 quote-time-log snapshots, 17,776 valid YES ticker-sides >= 2026-12-18) found **0 unscored YES candidates on every settled PT date 2026-12-18..2026-12-26**; 2026-12-27 has 1,189 unscored YES candidates / 28 games (NBA 638, NFL 413, NHL 138) and 2026-12-28 has 21, all unplayed at 10:35 PT; `research/forward_tracker/results.jsonl` still ends `26DEC25`. All remaining OPEN Scout leads are not scoreable yet (#225 lacks an authenticated prequote main-spread source; #354/#355 and #233/#235/#236 need a prospectively frozen cohort; the copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice).

## Hypothesis and prior-exposure disclosure

**Genuinely new factors (Blaine focus list: player matchups; coaching/handicapping inputs).**
The closing no-vig main-line over probability on NBA player props may leave a residual
calibration error when the opponent's defense has recently been unusually generous or stingy
to this player's position group or player archetype:

1. **Position-group defensive matchup (`dvp_posg_match`).** The opponent's as-of
   EWMA-allowed stat per minute to the player's position group, divided by the league-average
   per-minute rate for that position group (ratio ~1.0). If the closing prop line lags a soft
   or tough positional matchup, realized over rate rises (falls) with the factor at high (low)
   values. Two-sided: the sign of the residual slope is not assumed.
2. **Archetype defensive matchup (`dvp_arch_match`).** The same opponent-defense ratio, but by
   the player's prior-minute archetype (`big` / `creator` / `shooter` / `slasher` / `unknown`).
   A position-group average can hide an archetype-specific weakness (e.g. a shooter vs a
   defense that bleeds threes to shooters). Two-sided.

**Factor construction (from `data/nba_factors/player_features.pkl`, one row per player-game,
built by `models/nba_situ/features.py`; verified at source lines 325–345):**
- `dvp_{posg|arch}_{stat}` = `asof(opponent, key, stat/min, halflife=15, k=5, prior=league mean) / league mean`
  where `asof` uses `groupby(...).transform(lambda x: x.shift(1).ewm(...))` — **strictly earlier
  games only** (strictly prior to the target game's ET date).
- Market-aligned factor = the `dvp_*` column whose `stat` matches the target market:
  `player_points → pts`, `player_rebounds → reb`, `player_assists → ast`,
  `player_threes → tpm`.
- Coverage on the main-line panel is **100%** for all 8 underlying `dvp_*` columns (0 NaNs of
  73,943 rows). Ranges: `dvp_posg_match` 0.3508–1.9152 (median 0.9962, sd 0.0794, mean 0.9956);
  `dvp_arch_match` 0.4130–1.9770 (median 0.9970, sd 0.0949, mean 1.0010).
- Leakage guards (outcome-free preflight): zero target-game columns are extracted; the `dvp`
  columns depend only on strictly earlier team-games; sanity-check `|corr(factor, y)| < 0.25`
  (observed preflight 0.0133 and 0.0199).

**Prior exposure:** the `fs_nba_base.parquet` closing bookmaker-close-proxy panel was already used by
rounds 533 (GBDT residual challenger, worse), 536 (NB count decomposition, null), 541–548 (copula
dependence), 552 (scalar over-bias logit shift, NBA shape only), 556 (blowout context, null), and
557 (workload / return from absence, null). `dvp_posg_*` / `dvp_arch_*` were **not** among round
533's 78 GBDT feature columns and are not in `fs_nba_base.parquet`; they have 0 mentions in prior
round reports/PREREGs. No real-Kalshi ask is used here: the comparator is the closing no-vig
bookmaker consensus (bookmaker-close proxy), so this is a calibration-shape test, not an edge over
an executable price. 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions expected.

## Design (frozen)

- **Data:** all main-line half-integer rows of `fs_nba_base.parquet` with finite `line`,
  `0 < nv_over < 1`, `actual` present, `over == (actual > line)`, no duplicate
  `(gid, pid, market)` — 73,943 rows / 1,297 games / seasons 2023-24 (24,712 rows / 423 games),
  2024-25 (25,256 rows / 439 games), 2025-26 (23,975 rows / 435 games); left-joined on
  `(gid, pid)` to `player_features.pkl`; coverage 100% for both factors; 0 NaNs.
- **Baseline (both models same training rows):** logistic regression `y ~ 1 + logit(nv_over) + line`,
  fitted by maximum likelihood on training seasons only.
- **Challenger:** same baseline plus the standardized new factor(s) (z-scored using training-season
  mean and sd only), fitted by maximum likelihood on training seasons only. One coefficient per
  factor per fold; no refit on test rows; no clipping, no hyperparameter search.
- **Folds (chronological):**
  - Fold 1: train `2023-24` → test `2024-25` (25,256 rows / 439 games).
  - Fold 2: train `2023-24` + `2024-25` → test `2025-26` (23,975 rows / 435 games).
  - Pooled test rows = both test folds combined (same rows for baseline and challenger). Each test
    row is scored by the model fitted on its own training seasons.
    Expected **49,231 test rows / 874 games**.
- **Primary metric:** paired test-row Brier difference `ΔBrier = Brier(challenger) − Brier(baseline)`
  on `y = over`. Negative = challenger better.
- **Secondary:** paired test-row log-loss difference; per-fold ΔBrier sign; training coefficient
  sign and magnitude; descriptive `dvp_posg_match` and `dvp_arch_match` tercile realized over rates
  on test rows (not a registered look).

## Registered looks (3; sample id `nba_defense_matchup_fs_wf_2023_2026`, 3 looks, closed)

Capacity checked before scoring: `look_ledger.look_count('nba_defense_matchup_fs_wf_2023_2026')`
= **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. **`look1_dvp_posg`** — baseline + `z(dvp_posg_match)`; pooled test ΔBrier vs baseline.
2. **`look2_dvp_arch`** — baseline + `z(dvp_arch_match)`; pooled test ΔBrier vs baseline.
3. **`look3_both`** — baseline + `z(dvp_posg_match)` + `z(dvp_arch_match)`; pooled test ΔBrier vs
   baseline.

- **Uncertainty:** game-clustered bootstrap on `gid` (resample games with replacement, 2,000
  replicates, seed `20261229`), 95% percentile CI for each look; two-sided bootstrap p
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
- **Verification:** an independent local `verify_round559.py` re-checks counts, fold sizes, factor
  means, Brier/log-loss arithmetic from saved predictions, CI/Holm recomputation, and leakage
  guards. All checks must PASS.
- **Off-box compute (CoS-108):** extraction is a light read-only merge (no model fit, no bootstrap)
  written to `research/model_continuous/round_559/nba_defense_matchup_panel.csv`; the walk-forward
  fit and bootstrap run on Agent37 via `research/model_researcher/cos108_offload.sh`.

## Outcome metric expected counts (preflight, outcome-free)

- Source main-line rows 73,943; panel rows **73,943 / 1,297 games**; test rows expected
  **49,231 / 874 games** (fold 1: 25,256 rows / 439 games; fold 2: 23,975 rows / 435 games).
- `dvp_posg_match`: min 0.3508, median 0.9962, max 1.9152, sd 0.0794, mean 0.9956.
- `dvp_arch_match`: min 0.4130, median 0.9970, max 1.9770, sd 0.0949, mean 1.0010.
- Join coverage on main-line rows: 1.0000 for all 8 underlying `dvp_*` columns; 0 NaNs.
