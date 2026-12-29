# Round 565 pre-registration — full-season multi-season walk-forward test of closing no-vig probability curvature (quadratic logit term) on NBA main-line player props

**Written:** 2026-12-27 ~15:35 PT, before copying the panel or fitting any model or scoring any outcome metric.
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward on the read-only closing-line panel, moved to a **non-linear model class** after 9 straight single-factor linear-logit-residual nulls (rounds 556–564).

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (checked 2026-12-27 ~15:25 PT: no `*union*` artifact).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture established; the Nov 29 holdout check stays WAITING with held-out OOS = 0.
- **P1** is locked **BLOCKED** and **not picked**. P2 DONE/BLOCKED; P3–P5 BLOCKED; P6 BLOCKED. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- **No fresh settled real-Kalshi per-leg slice is scoreable this round** (checked 2026-12-27 ~15:25 PT): `research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT, 0 `27DEC26` rows; `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 2026-12-27 06:43 PT) has 0 `27DEC26` rows and ends at `26DEC26` (scored by rounds 549/550/554/555 quote-time-log slices); the 2026-12-27 PT slate (first tips NHL 14:00 PT, NBA 15:00 PT, NFL 17:20 PT) was not settled at ~15:25 PT. OPEN Scout leads are not scoreable this round (same reasons as round 564: #225 lacks an authenticated prequote main-spread source; #397–#400 need a settled fresh real-Kalshi panel; copula/joint-quote leads need a real joint/SGP quote panel not on disk; round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice).
- `research/model_continuous/round_565/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Hypothesis and prior-exposure disclosure

Rounds 552 and 556–564 showed that the closing bookmaker **no-vig main-line "over" probability on NBA props is persistently above the realized over rate** (round 564: realized over 0.477240 vs mean raw no-vig 0.492956 vs mean baseline p 0.474199 on 49,231 test rows), and round 552 found that a **training-only scalar logit shift** of the over probability beat the raw no-vig probability on NBA (ΔBrier −0.000234, Holm p 0.0211, shape criterion met) while confirming the mispricing is tiny. That leaves the **shape** of the closing probability's miscalibration open: is the residual miscalibration a **symmetric tail compression/expansion** around the typical probability (a curvature term in the logit), or is it only a constant level shift?

**New model class (not another single-factor residual):** this round tests a **quadratic term in the centered logit of the market probability**,
`L = logit(p_raw)` (p_raw clipped to `[1e-6, 1 − 1e-6]`), `q = ((L − mu_L_train) / sd_L_train)^2`,
added to the exact baseline design used in rounds 556–564 (`y ~ 1 + L + line`), fitted per fold on training seasons only. `q` is a deterministic function of the closing probability (no new column, no new data source, no outcome information). A positive coefficient means the market probability is **over-confident in the tails** relative to a logit-linear calibration; a negative coefficient means the market probability is **compressed toward the middle** in the tails. Two-sided test.

**Prior exposure:** the NBA closing bookmaker-close-proxy panel `fs_nba_base.parquet` (73,943 rows / 1,297 games; sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`) was already used by rounds 533–564 (GBDT residual, NB count decomposition, copulas, scalar logit shift, 9 single-factor context rounds). This panel is **reused and exposed**; it is a bookmaker-close proxy, not a Kalshi ask. Look ledger capacity checked before scoring: `look_ledger.look_count('nba_closing_curvature_fs_wf_2023_2026')` = **0**. No prior round in this loop registered a quadratic/curvature calibration look (searched `LOOK_LEDGER.jsonl` for quadratic/curvature/spline/platt: 0 rows; round 552's Platt fit was descriptive only, reported per sport×fold with no registered look).

**Lead counterargument (pre-registered):** the comparator is the **sharp closing no-vig bookmaker consensus**, not a Kalshi ask and not an executable price. The baseline `y ~ 1 + L + line` already re-fits the logit scale and the line, so any curvature gain must come from a genuinely non-linear tail shape that survives out of season. With 2-season and 1-season training folds the curvature coefficient will be estimated on ~25k training rows and can easily be noise; the expected effect is at most order 0.0002–0.0005 Brier. **No real Kalshi ask, no promotion, no tradable edge.**

## Data (read-only; verified outcome-free counts this round)

- **Input panel:** columns `gid, pid, season, market, line, p_raw, y` copied verbatim from the round 564 extraction file `research/model_continuous/round_564/nba_vacated_age_benchq_panel.csv` (itself the read-only extraction of `research/runpod_gpu/batch14_build/data/fs_nba_base.parquet`, sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`, because the canonical `research/freebuff_runs/fs_nba_base.parquet` path is missing locally). The round 565 copy is `research/model_continuous/round_565/nba_panel.csv`; its sha256 is recorded in `extract_meta.json`. The parquet is **not** re-read locally this round (local RAM was below the 3 GiB CoS-108 floor during setup).
- Rows: 73,943 / 1,297 games; seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); markets points 19,347, rebounds 19,146, assists 18,195, threes 17,255; no duplicate `(gid, pid, market)`; `0 < p_raw < 1`; `y ∈ {0,1}`; 0 NaNs in `line, p_raw, y`.
- **Test rows (pre-registered expected counts, outcome-free):** pooled 49,231 rows / 874 games (fold 1 = 25,256 / 439 games; fold 2 = 23,975 / 435 games); scoring markets (points + threes) 24,464 rows; non-scoring markets (rebounds + assists) 24,767 rows.

## Design (frozen)

- **Folds (chronological, game-disjoint):** fold 1: train `2023-24` → test `2024-25`; fold 2: train `2023-24` + `2024-25` → test `2025-26`. Each test row is scored by the model fitted on its own training seasons.
- **Baseline (per fold):** logistic regression MLE `y ~ 1 + L + line` fitted on training seasons only, tiny ridge 1e-6 on non-intercept slopes (identical to rounds 556–564; expected to reproduce baseline Brier 0.244839 / LL 0.682634 on the pooled test rows).
- **Challenger (per fold):** the same baseline plus `q = ((L − mu_L_train) / sd_L_train)^2`, where `mu_L_train` and `sd_L_train` are the training-season mean and population SD of `L`; one coefficient per fold; no refit on test rows; no clipping; no hyperparameter search.
- **Primary metric:** paired test-row Brier difference `ΔBrier = Brier(challenger) − Brier(baseline)` on `y` (negative = challenger better).
- **Secondary:** paired test-row log-loss difference; per-fold ΔBrier sign; fitted curvature coefficient per fold; descriptive calibration bands of `p_raw` on test rows (realized over rate vs mean raw `p_raw`), per-market descriptive ΔBrier — descriptive only, not registered looks.
- **Uncertainty:** game-clustered bootstrap on `gid` (resample games with replacement, 2,000 replicates, seed `20261265`), 95% percentile CI for each look; two-sided bootstrap p `= 2*min((1 + #{Δ*>=0})/(B+1), (1 + #{Δ*<=0})/(B+1))`; Holm adjustment across the 3 looks at α = 0.05.
- **Paper-only shape criterion for a "shape" claim:** a look must have (a) CI excluding 0, (b) Holm-adjusted p < 0.05, (c) the same sign of ΔBrier in both folds, and (d) negative ΔBrier (challenger better).
- **No promotion** regardless of outcome: bookmaker-close-proxy calibration test, not a real-Kalshi or executable-price test.
- **Leakage guards:** `q` is a deterministic function of `p_raw` only; assert no inf/NaN; assert challenger and baseline are scored on the identical row set per look; assert test-row counts match the pre-registered counts; assert model convergence for every fit (gradient check, max |grad| < 1e-4); assert train/test `gid` sets are disjoint in every fold; assert `|corr(p_raw, y)| < 0.25` on the panel.
- **Verification:** an independent local `verify_round565.py` re-checks counts, fold sizes, Brier/log-loss arithmetic from saved test predictions, baseline reproduction (matches 0.244839 / 0.682634), bootstrap CI/Holm recomputation, and guards. All checks must PASS.
- **Off-box compute (CoS-108):** the panel CSV is uploaded to Agent37; the walk-forward fit and bootstrap run via `research/model_researcher/cos108_offload.sh`. Only tiny file-copy, merge and verification work runs locally.

## Registered looks (3; sample id `nba_closing_curvature_fs_wf_2023_2026`, 3 looks, closed)

Capacity checked before scoring: `look_ledger.look_count('nba_closing_curvature_fs_wf_2023_2026')` = **0**.

1. **`look1_pooled_curvature`** — pooled all-4-market test rows (49,231 rows / 874 games); challenger (baseline + q) minus baseline pooled test ΔBrier.
2. **`look2_scoring_curvature`** — scoring markets (points + threes) test rows (24,464 rows); same design, with **both baseline and challenger fitted on training rows restricted to scoring markets**.
3. **`look3_nonscoring_curvature`** — non-scoring markets (rebounds + assists) test rows (24,767 rows); same design, with **both baseline and challenger fitted on training rows restricted to non-scoring markets**.

- **Exposed counts:** 49,231 bookmaker-close-proxy test rows; **real-Kalshi comparisons = 0; prospective legs = 0; held-out OOS = 0; clock snapshots = 0; promotions = 0.**
- Paper only. No bets, orders, RFQs, spending, Firecrawl use, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
