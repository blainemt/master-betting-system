# Round 511 preregistration — full-season multi-season walk-forward test of NHL team prior-10-game PDO mean reversion on skater points/SOG props and box outcomes

Written 2026-12-22 PT (2026-12-23 07:05 UTC), after metadata-only preflight and before scoring outcomes by the factor.

## Queue assignment

Checked in order per IDEA_QUEUE.md:
- No OPEN `## CURRENT` item is scoreable with new data now: CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on an eligible live-clock capture; CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14 are BLOCKED; CURRENT 15 BLOCKED; CURRENT 19 DONE; P1 is locked BLOCKED; P2 DONE for paper replay / BLOCKED for production enable; P3-P6 BLOCKED. P1 was not picked.
- Assigned date checks: the December 18 printed Model % reliability refresh exists at `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (round 503); the frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks; the November 29 holdout adds **0 qualifying held-out OOS comparisons**. Round 450 CBB capture was not reopened.
- The 2026-12-22 PT HARD RULE FORBIDDEN item: no new settled real-Kalshi tickers/dates exist since round 510. `research/forward_tracker/results.jsonl` still has **28,182 unique settled tickers** and **5,239** eligible post-Dec-18 dedup pre-tip legs (Dec 19/21/22), identical to round 510's scored slice, so rescoring it would have 0 newly settled dates and 100% leg overlap with round 510. Dec 2-17 chalk_capture/forward-tracker slices are also forbidden (>20% overlap).
- Chosen work is the top item of the 2026-12-22 priority queue (a): **full-season multi-season walk-forward tests (PRIMARY per Dec 16 standing order)**. This is a fresh historical walk-forward using `research/freebuff_runs/fs_nhl_dataset.parquet` and `research/freebuff_runs/fs_nhl_contracts_features.parquet`, which have not been scored on this factor; it has **0 leg overlap** with the Dec 2-17 or Dec 19-22, 2026 real-Kalshi cohorts.

## Hypothesis and prior-exposure disclosure

**Factor:** own-team prior-10-game PDO (`pdo10` in `fs_nhl_dataset`): team shooting percentage plus save percentage over the team's previous up-to-10 games (minimum 5 prior games), minus 1.000, expressed in percentage points (`pdo_pp = 100 * pdo10`, so 1 unit = 1 pp PDO). Higher PDO = team has been finishing above expectation and/or saving above expectation. Mean-reversion hypothesis: high prior PDO predicts lower next-game skater point production than the market's closing probability implies (negative log-odds coefficient on over), and low prior PDO predicts higher production. The SOG outcome tests whether the factor affects shot volume or only finishing.

**Prior exposure disclosure (blunt):** `pdo10` is not a brand-new raw variable. It was computed by `research/nhl_factors/features.py` and included as one of dozens of covariates in five small exposed Dec-2026 research GBDT feature lists (`fbq178`, `fbq205`, `fbq207`, `fbq149`, `fbq021`, `ppa004`) and in the team game-line factor study `research/nhl_factors` (G17 pdo10 home-away on ML; G18/G19/G26 / `models/nhl_situ` team game-line model). It is **not** in `engine/` production code (grep: 0 matches), and it is **not** in the full-season NHL prop study feature lists (`fs_nhl_eval.py`, `fs_gbdt_nhl.py` do not include pdo10/sh10). No isolated OOS skater-prop coefficient or price test exists (`research/library/FACTORS_NHL_EFFECTS.md`: "Unknown; no isolated price test verified"). This round is the first isolated full-season multi-season walk-forward test of PDO mean reversion on skater points/SOG props. It is not a re-run of a previously scored prop factor, but the factor family itself has prior research exposure.

**Strongest counterargument (pre-registered):** the prop market closes may already fully incorporate team PDO, so the added coefficient can be zero or the sign can be noise; the historical contract price is a bookmaker closing consensus (`market_p`), **not a real Kalshi ask**, and the team-level factor has small effective sample size (~284 test games in the contract panel; many skaters share one team PDO per game). The 2026-27 fold is early-season only because the precomputed `pdo10` column is missing on box-only 2026-27 rows. Any positive result would be research evidence only and cannot be promoted without a fresh real-Kalshi ask test.

## Data and fixed walk-forward folds

Read-only inputs only; no SQLite/DB writes, no live APIs, no bets/orders/RFQs.

1. `research/freebuff_runs/fs_nhl_contracts_features.parquet` (14,298 rows; 2023-24..2026-27; 2 markets: player_points, player_shots_on_goal; binary `y` = over hit; `market_p` = vig-free bookmaker closing consensus probability for over). Usable rows require non-missing `y`, `market_p` in (0,1), `pdo10`, `opp_pdo10`: **14,043 rows, 381 games**. Season counts: 2023-24 3,768 rows / 97 games / 95 dates; 2024-25 3,035 / 96 / 96; 2025-26 3,093 / 92 / 92; 2026-27 4,147 / 96 / 14 dates (2026-10-07..2026-10-20).
2. `research/freebuff_runs/fs_nhl_dataset.parquet` (161,297 skater-games; 4,481 games). Box-score usable rows require non-missing `pdo10`, `opp_pdo10`, `toi_prior`, `point_rate60_prior`, `sog_rate60_prior`, `y_points`, `y_sog`: **143,770 rows**. By season: 2023-24 44,166 / 1,227 games / 171 dates; 2024-25 47,045 / 1,307 / 178; 2025-26 47,231 / 1,312 / 167; 2026-27 5,328 / 148 / 22 dates (through 2026-10-20; the other 14,292 box-only 2026-27 rows have pdo10 missing and are excluded).

**Fixed folds (strictly chronological, no test-season outcome enters any fit, scaling, sign, or threshold):**
- Fold 1: fit on 2023-24 only → test 2024-25.
- Fold 2: fit on 2023-24 + 2024-25 → test 2025-26.
- Fold 3: fit on 2023-24 + 2024-25 + 2025-26 → test 2026-27 rows with the prior feature available (contracts Oct 7-20; box rows through Oct 20).
Contract test rows pooled over folds: 3,035 + 3,093 + 4,147 = **10,275 rows / 284 games**. Box test rows pooled over folds: 47,045 + 47,231 + 5,328 = **99,604 rows / 2,767 games**.

**Factor validation preflight (no outcome direction opened):** independently reconstructed prior-10-game PDO from team box totals over prior team games matched the packaged `pdo10` column on 8,003 team-games: correlation 0.99535, mean absolute difference 0.001992, max 0.01476; `research/nhl_factors/FEATURES.md` defines pdo10 as PRIOR. Use packaged `pdo10` as-is.

## Frozen models and endpoints

### A. Contract panel (primary; bookmaker-close price proxy)

For each contract row:
- `m = logit(clip(market_p, 1e-4, 1 - 1e-4))`
- `d_sog = 1` if `stat == 'sog'` else 0
- `pdo_pp = 100 * pdo10` (own team, strictly prior)

Fit by unpenalized logistic regression (Newton-Raphson) on each training fold:
- Baseline B: `y ~ 1 + m + d_sog` (market-only recalibrated baseline, allowing intercept/slope and stat-specific level).
- Challenger C: `y ~ 1 + m + d_sog + pdo_pp`.

Score every row in the next season with the fold's fitted models. Report raw `market_p` Brier for context, baseline Brier, challenger Brier, log-loss, and **ΔBrier = mean(p_C - y)^2 - mean(p_B - y)^2** (negative = challenger better) pooled over the three folds, plus per-fold and per-stat descriptive breakdowns and per-fold β(pdo_pp) (log-odds per +1 pp PDO).

### B. Box-score panel (secondary; outcome scoring rule, no market price)

Separately for `y_points` and `y_sog`:
- Offset `log(mu0)` with `mu0 = max(rate60_prior * toi_prior / 60, 1e-6)` (prior player rate × prior TOI; all usable rows have mu0 > 0).
- Baseline: Poisson GLM with intercept + offset.
- Challenger: Poisson GLM with intercept + `pdo_pp` + offset.
Fit by IRLS on each training fold, score next season; report mean per-row Poisson log-likelihood gain (challenger − baseline; positive = better) pooled over folds, per-fold values, and β(pdo_pp) / IRRs per fold.

## Statistics, multiplicity, and registered looks

- Primary effect intervals: 2,000-draw game-cluster percentile bootstrap over test rows (cluster = `gid`; resample games with replacement; seed 20261222), separately for each endpoint. Report 95% CI.
- One new sample family ID: `nhl_pdo10_skater_fs_wf_2023_2026`. Before scoring, run `look_ledger.check_planned_looks({sample_id: 3})`; do not score if capacity is exceeded.
- Exactly **3 pre-registered looks** (Holm correction across the 3):
  1. `contracts_dBrier_vs_cal_market` — pooled contract ΔBrier vs baseline; n=10,275.
  2. `box_points_dLL_per_row` — pooled skater points mean log-likelihood gain; n=99,604.
  3. `box_sog_dLL_per_row` — pooled skater SOG mean log-likelihood gain; n=99,604.
- Per-fold and per-stat breakdowns, raw market Brier, and coefficient tables are descriptive decompositions of these 3 registered looks, not additional claims. Register all 3 in `research/model_continuous/LOOK_LEDGER.jsonl` under round `511` after computation.
- Two-sided normal p-values from bootstrap SE (z = effect / bootstrap_sd), Holm step-down over the 3 looks. No promotion, no production/blend/threshold/model change regardless of outcome because historical prices are bookmaker consensus proxies, not real Kalshi asks. Follow-up gate only: if the primary contract ΔBrier 95% CI lies entirely below 0, Holm p < 0.05, and the fitted β(pdo_pp) is negative in at least 2 of 3 folds, record a lead for a fresh real-Kalshi-ask forward test; otherwise close this lead as no edge.

## Limitations

- `market_p` is a vig-free bookmaker closing consensus from `data/projection_cache/nhl_contracts.pkl`, not a Kalshi ask; ROI vs Kalshi cannot be computed from this historical panel.
- 2026-27 test folds are restricted to rows where the prior feature is available: contracts only 2026-10-07..2026-10-20; box rows through 2026-10-20 (the 14,292 box-only 2026-27 skater rows have missing `pdo10`).
- No new real-Kalshi prices; this round's real-Kalshi new comparison count is 0, exposed real-Kalshi comparisons 0, held-out OOS 0, promotions 0.
- No clock snapshots, bets, orders, RFQs, or changes outside this round folder, the queue status line, the look ledger, and a backlog append.
