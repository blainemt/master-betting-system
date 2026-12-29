# Round 560 pre-registration — full-season multi-season walk-forward test of NBA coaching-rest / rotation-tendency context on closing no-vig main-line prop probabilities

**Written:** 2026-12-27 ~11:45 PT, before scoring any outcome metric with the factors.
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward factor test. CURRENT 9 remains OPEN / WAITING (no unioned historical-tier ledger exists in `data/` or `scripts/`). CURRENT 10 remains OPEN / WAITING (no eligible live-clock capture; the Nov 29 holdout check stays WAITING with 0 held-out OOS). P1 is locked BLOCKED and not picked; P2 DONE/BLOCKED; P3–P5 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round: round-560 outcome-free inventory at 11:28 PT (551 quote-time-log snapshots, 35,715 valid YES ticker-sides >= 2026-12-18) found **0 unscored YES candidates on every settled PT date 2026-12-18..2026-12-26**; 2026-12-27 has 2,651 valid YES, 1,413 already scored, 1,238 unscored / 28 games (NBA 670, NFL 413, NHL 155), all unplayed at 11:28 PT; 2026-12-28 has 21 unscored / 1 game; `research/forward_tracker/results.jsonl` still ends `26DEC25` and chalk settlements end `26DEC26`. All remaining OPEN Scout leads are not scoreable yet (#225 lacks an authenticated prequote main-spread source; #354/#355 and #233/#235/#236 need a prospectively frozen cohort; the copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice).

## Hypothesis and prior-exposure disclosure

**Genuinely new test factors (Blaine focus list: coaching tendencies — pace, blowout rest, late-game fouling; queue lead from round 556 to reopen the blowout-rest hypothesis with actual coach rest decisions).**
The closing no-vig main-line over probability on NBA player props may leave a residual
calibration error when the player's team has recently shown a strong rotation-rest /
depth tendency:

1. **Coach pull-when-leading tendency (`t_pull_when_leading`).** The team's as-of
   conditional-trait difference `t_q4_close_starter_min − t_q4_lead_starter_min`: the
   prior EWMA-style mean (pseudo-count 8, shrunk to league mean) of starting-five
   combined minutes in games entering Q4 within ±6 points MINUS the same in games
   entering Q4 up ≥ 12. A high value means this coach sits his starters unusually early
   in big leads. If the closing line has not fully priced team-specific blowout-rest
   behavior, realized counting-stat over rates could fall at high values (or rise if the
   market over-adjusts). Two-sided: the sign of the residual slope is not assumed.
2. **Bench minute share (`t_bench_share`).** The team's prior EWMA (halflife 15 games,
   shrink k = 5 toward league mean) of bench minutes / team minutes. A rotation-depth
   tendency: deep-bench teams give starters fewer minutes, which could leave a residual
   downward bias in prop over rates if the closing line lags rotation depth. Two-sided.

**Factor construction (from `data/nba_factors/player_features.pkl`, one row per player-game,
built by `models/nba_situ/features.py`; verified at source lines 229–241 `asof` helper,
281, 290–291 conditional team traits, 296–308 trait builds):**
- `t_bench_share = asof(tg, team, bench_share, halflife=15, k=5, prior=league mean)` where
  `asof` uses `groupby(team)[col].transform(lambda x: x.shift(1).ewm(...).mean())` —
  **strictly earlier team-games only**.
- `t_pull_when_leading = t_q4_close_starter_min − t_q4_lead_starter_min`, where each
  `t_q4_*` component is `(prior cumulative sum + k*league_mean)/(prior count + k)` with
  `k = 8` over strictly earlier team-games where the Q4-entry margin condition held
  (`|margin_q3| <= 6` for close; `margin_q3 >= 12` for leading big). **Strictly prior.**
- Coverage on the main-line panel is **100%** for both factors (0 NaNs of 73,943 rows).
  Ranges: `t_pull_when_leading` 0.2009–25.2093 (median 11.9636, sd 4.5991, mean 12.2211);
  `t_bench_share` 0.2647–0.4511 (median 0.3734, sd 0.0280, mean 0.3702).
- Leakage guards (preflight): zero target-game columns are extracted; both factors depend
  only on strictly earlier team-games; sanity-check `|corr(factor, y)| < 0.25`
  (observed preflight 0.0058 and 0.0015).

**Prior exposure:** the `fs_nba_base.parquet` closing bookmaker-close-proxy panel was already
used by rounds 533 (GBDT residual challenger, worse), 536 (NB count decomposition, null),
541–548 (copula dependence), 552 (scalar over-bias logit shift), 556 (blowout context, null),
557 (workload / return from absence, null), 558 (threes shot luck, null), and 559 (opponent
defensive matchup, null). `t_pull_when_leading` and `t_bench_share` were **not** among round
533's 78 GBDT feature columns, are not in `fs_nba_base.parquet`, and have 0 mentions in prior
round reports/PREREGs. Disclosed prior exposure outside this loop: these two columns were
built by `models/nba_situ/features.py` and were included in the research/nba_factors NS1
combined Ridge/XGB model screen vs real closing lines (Dec 15 2026 RESULTS: 38 tests, 0
survivors, combined-model gains did not survive the vig; the features ship only as "Context
(not a proven edge)" pick reasons). They were never tested individually as additive-logit
terms on the closing no-vig consensus in this full-season walk-forward design. No real-Kalshi
ask is used here: the comparator is the closing no-vig bookmaker consensus (bookmaker-close
proxy), so this is a calibration-shape test, not an edge over an executable price.
0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions expected.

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
  sign and magnitude; descriptive `t_pull_when_leading` and `t_bench_share` tercile realized over
  rates on test rows (not a registered look).

## Registered looks (3; sample id `nba_coach_rest_rotation_fs_wf_2023_2026`, 3 looks, closed)

Capacity checked before scoring: `look_ledger.look_count('nba_coach_rest_rotation_fs_wf_2023_2026')`
= **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. **`look1_pull_lead`** — baseline + `z(t_pull_when_leading)`; pooled test ΔBrier vs baseline.
2. **`look2_bench_share`** — baseline + `z(t_bench_share)`; pooled test ΔBrier vs baseline.
3. **`look3_both`** — baseline + `z(t_pull_when_leading)` + `z(t_bench_share)`; pooled test ΔBrier vs
   baseline.

- **Uncertainty:** game-clustered bootstrap on `gid` (resample games with replacement, 2,000
  replicates, seed `20261230`), 95% percentile CI for each look; two-sided bootstrap p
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
- **Verification:** an independent local `verify_round560.py` re-checks counts, fold sizes, factor
  means, Brier/log-loss arithmetic from saved predictions, CI/Holm recomputation, and leakage
  guards. All checks must PASS.
- **Off-box compute (CoS-108):** extraction is a light read-only merge (no model fit, no bootstrap)
  written to `research/model_continuous/round_560/nba_coach_rest_panel.csv`; the walk-forward
  fit and bootstrap run on Agent37 via `research/model_researcher/cos108_offload.sh`.

## Outcome metric expected counts (preflight, outcome-free)

- Source main-line rows 73,943; panel rows **73,943 / 1,297 games**; test rows expected
  **49,231 / 874 games** (fold 1: 25,256 rows / 439 games; fold 2: 23,975 rows / 435 games).
- `t_pull_when_leading`: min 0.2009, median 11.9636, max 25.2093, sd 4.5991, mean 12.2211.
- `t_bench_share`: min 0.2647, median 0.3734, max 0.4511, sd 0.0280, mean 0.3702.
- Join coverage on main-line rows: 1.0000 for both factors; 0 NaNs.
