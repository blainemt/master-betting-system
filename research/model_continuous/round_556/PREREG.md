# Round 556 pre-registration — full-season multi-season walk-forward test of NBA prior blowout-script context on closing no-vig main-line prop probabilities

**Written:** 2026-12-27 ~07:20 PT, before scoring any outcome metric with the factor.
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward factor test. CURRENT 9 and CURRENT 10 remain OPEN / WAITING (no unioned historical-tier ledger; no eligible live-clock capture). P1 locked BLOCKED (not picked); P2 DONE/BLOCKED; P3–P5 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round: `research/forward_tracker/results.jsonl` still ends `26DEC25`; Dec 26 PT quote-log legs were fully scored by rounds 549/550/551; Dec 27 PT games are unplayed at 07:07 PT. The remaining OPEN Scout leads are not scoreable yet (#225 lacks an authenticated prequote main-spread source; #397/#398/#399/#400 need post-Dec-23/24/25 game counts not yet reached; #233/#235/#236 need a prospectively frozen cohort; the copula-vs-joint-quote leads need a real joint/SGP quote panel that is not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice).

## Hypothesis and prior-exposure disclosure

**Genuinely new factor (Blaine focus list: coaching tendencies — blowout rest).** The closing no-vig
main-line over probability on NBA player props may be miscalibrated in games the pregame team
strength context says are likely blowouts, because coaches rest starters late in large leads
(blowout/garbage time), pushing the realized stat distribution below the closing line relative to
the market's main-line probability. Two-sided: a negative residual slope of the blowout-script
covariate on the over outcome (over-probability too high in likely blowouts) is the mechanism;
a positive slope goes the other way.

**Factors (strictly prior; from `research/freebuff_runs/fs_nba_base.parquet`, built by
`fs_nba_build.py` from team games strictly before the target game):**
1. `blowout_proxy` = `abs(rating_home − rating_away + 2.5)` where `rating_prior` is each team's
   prior 20-game rolling mean margin (shifted; 0 before any prior game). Larger = larger prior
   expected margin.
2. `blowout_rate_prior` = mean of the two teams' prior 20-game rolling share of blowout games
   (`blowout_game`, shifted; 0 before any prior game).

Both are computed only from games strictly before the target game in the panel build; target-game
columns (`blowout_sens`, `margin_actual`, `min_actual`, `actual`, `over`, etc.) are excluded.

**Prior exposure:** the `fs_nba_base.parquet` closing bookmaker-close-proxy panel was already used
by rounds 533 (GBDT residual challenger, worse), 536 (NB count decomposition, null), 541–548
(copula dependence), and 552 (scalar over-bias logit shift, NBA shape only). Those tests did not
test this factor as a standalone coefficient. The two blowout columns were included only among 78
inputs in round 533's GBDT challenger (which was worse than baseline overall); they have never been
scored as a standalone pre-registered factor on this panel. No real-Kalshi ask is used here: the
comparator is the closing no-vig bookmaker consensus (bookmaker-close proxy), so this is a
calibration-shape test, not an edge over an executable price. 0 real-Kalshi comparisons, 0 held-out
OOS, 0 promotions expected.

## Design (frozen)

- **Data:** all main-line half-integer rows of `fs_nba_base.parquet` with finite `line`, `0 < nv_over < 1`,
  `actual` present, `over == (actual > line)`, no duplicate `(gid, pid, market)` — expected 73,943 rows /
  1,297 games / seasons 2023-24, 2024-25, 2025-26 (re-verified in extraction).
- **Baseline (both models same training rows):** logistic regression `y ~ 1 + logit(nv_over) + line`,
  fitted by maximum likelihood on training seasons only.
- **Challenger:** same baseline plus the standardized new factor (z-scored using training-season mean
  and sd only), fitted by maximum likelihood on training seasons only. One coefficient per factor per
  fold; no refit on test rows; no clipping, no hyperparameter search.
- **Folds (chronological):**
  - Fold 1: train `2023-24` → test `2024-25`.
  - Fold 2: train `2023-24` + `2024-25` → test `2025-26`.
  - Pooled test rows = both test folds combined (same rows for baseline and challenger). Each test
    row is scored by the model fitted on its own training seasons.
- **Primary metric:** paired test-row Brier difference `ΔBrier = Brier(challenger) − Brier(baseline)`
  on `y = over`. Negative = challenger better.
- **Secondary:** paired test-row log-loss difference; per-fold ΔBrier sign; training coefficient sign
  and magnitude; descriptive terciles of the factor on test rows.

## Registered looks (3; sample id `nba_blowout_script_prop_fs_wf_2023_2026`, 3 looks, closed)

1. **`blowout_proxy` added to baseline** — pooled test ΔBrier vs baseline (all main-line rows).
2. **`blowout_rate_prior` added to baseline** — pooled test ΔBrier vs baseline (all main-line rows).
3. **Both `blowout_proxy` and `blowout_rate_prior` added together** — pooled test ΔBrier vs baseline.

- **Uncertainty:** game-clustered bootstrap on `gid` (resample games with replacement, 2,000
  replicates, seed `20261227`), 95% percentile CI for each look; two-sided bootstrap p
  `= 2*min( (1+ #{Δ*>=0})/(B+1), (1+ #{Δ*<=0})/(B+1) )`; Holm adjustment across the 3 looks at
  α = 0.05.
- **Paper-only shape criterion for a "shape" claim:** a look must have (a) CI excluding 0,
  (b) Holm-adjusted p < 0.05, (c) the same sign of ΔBrier in both folds.
- **No promotion** regardless of outcome: this is a bookmaker-close-proxy calibration test, not a
  real-Kalshi or executable-price test. Any positive result is a paper-only lead for a later
  frozen test against real Kalshi asks on a fresh cohort.
- **Leakage guard:** factor columns must be strictly-prior; assert no NaNs, no inf; assert the
  challenger and baseline are scored on the identical row set; assert test-row count matches
  expected fold sizes; assert model convergence for every fit.
- **Verification:** an independent local `verify_round556.py` re-checks counts, fold sizes,
  feature means, Brier/log-loss arithmetic from saved predictions, CI/Holm recomputation, and
  flag=0 leakage. All checks must PASS.

## Outcome metric expected counts (preflight, outcome-free)

- Panel rows 73,943 / 1,297 games; test rows expected 49,231 / 874 games
  (fold 1: 2024-25 rows; fold 2: 2025-26 rows).
- `blowout_proxy`: min 0.000, median 6.85, max 31.667, sd 5.885; `blowout_rate_prior`: min 0.0,
  median 0.20, max 0.50, sd 0.071; 0 missing on both.
