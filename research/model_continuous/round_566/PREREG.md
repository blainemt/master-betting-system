# Round 566 pre-registration — full-season multi-season walk-forward calibration test on NBA closing no-vig alt-line translation probabilities (85–95% safe-leg bands)

**Written:** 2026-12-27 ~16:35 PT, after inspecting only schema, row/column counts, missingness, alt-line validity, fold sizes and probability-band counts. **No Brier, log-loss, realized hit rate, calibration or effect-direction metric was computed before this file.**
**Sample id:** `nba_alt_rung_highprob_calib_fs_wf_2023_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward on the read-only multi-season closing panel, extended to the wide-support alt-line ladder rows as the round 565 report recommended.

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as round 565; no `*union*` artifact).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture established; the Nov 29 holdout check stays WAITING with held-out OOS = 0.
- **P1** is locked **BLOCKED** and **not picked**. P2 DONE/BLOCKED; P3–P6 BLOCKED. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- **No fresh settled real-Kalshi per-leg slice is scoreable this round.** The 2026-12-27 PT slate was not settled when the prior round checked (~15:25 PT) and the Dec 27 holdout lock forbids opening Dec 27, 2026+ outcomes (`max_date <= 2026-12-26`); `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25` and `research/strategy_lab/chalk_capture/data/settled.jsonl` ends at `26DEC26` (scored by rounds 549/550/554/555), so no fresh unscored settled slice exists and no Dec 27+ result was opened. OPEN Scout leads remain unscoreable for the same reasons as round 565 (#225 lacks an authenticated prequote main-spread source; #397–#400 need a settled fresh real-Kalshi panel; copula/joint-quote leads need a real joint quote panel not on disk; the NFL `alt_dist-v1` lead waits for a settled Dec 27+ slice).
- `research/model_continuous/round_566/` had no earlier PREREG / REPORT / script work (only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`); nothing was left to finish.

## Hypothesis and prior-exposure disclosure

Rounds 552 and 556–565 used the NBA closing bookmaker no-vig **main-line** panel `fs_nba_base.parquet` (73,943 rows / 1,297 games). Round 552 found the raw no-vig over probability is mildly over-priced on main lines (training-only scalar logit shift; ΔBrier −0.000234 on NBA); rounds 556–564 found 9 straight single-factor residual nulls; round 565 tested a quadratic logit curvature term on main lines and found it null, with the explicit lead that **future tail/calibration-shape tests should use the alt-line ladder rows where probabilities span a wide range** because main-line probabilities cluster near 0.50 (logit sd 0.246–0.278).

The same panel carries **synthetic alt-line rungs** around each main line: `alt_line_yes_k = line − k` (k=1..6), `alt_line_no_k = line + k` (k=1..8), with outcomes `hit_yes_k = 1(actual > alt_line_yes_k)`, `hit_no_k = 1(actual < alt_line_no_k)` and translation probabilities `p_implied_yes_k`, `p_implied_no_k`. Per the round 536 PREREG (provenance from `fs_nba_build.py`), `p_implied_*` is **not a bookmaker alt-line price**: it is the panel's parametric alt-line shape built from the **same closing bookmaker main-line no-vig probability (`nv_over`) plus the player's prior SD** (Gaussian CDF for points/rebounds/assists; Poisson survival for threes). Round 536 scored these same alt-rung columns only for a Negative Binomial count-decomposition challenger vs this Gaussian/Poisson proxy and vs the empirical prior (all 3 registered looks crossed 0; per-market signs mixed). **No prior `model_continuous` round has tested a fitted calibration correction of these alt-rung translation probabilities, and none has scored the 85–95% safe-leg band by side.**

**New question:** on the wide alt-line support, is the raw alt-line translation probability calibrated out of season? Specifically: (1) does a training-only 2-parameter logistic recalibration beat the raw translation across all alt rungs; (2) in the 85–95% safe-leg band, does a training-only in-band logit shift fix a systematic over- or under-statement for lowered YES floors; and (3) for the same band's high-alt NO rungs used as safe NO legs? A positive/negative sign is possible in either direction.

**Prior exposure:** the source parquet (`sha256 c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`) was used by rounds 533/535–565 and round 536; the panel is **reused and exposed**. Look ledger capacity checked before scoring: `look_ledger.look_count('nba_alt_rung_highprob_calib_fs_wf_2023_2026')` = **0**; a scan of existing sample ids found no alt-rung calibration sample (only `nba_count_decomp_altline_fs_wf_2023_2026`, round 536, which tested NB vs proxy, not recalibration).

**Lead counterargument (pre-registered):** the comparator is **not a Kalshi ask, not an executable price, and not even a bookmaker alt-line quote**. `p_implied_*` is the panel's Gaussian/Poisson translation anchored at the main-line no-vig probability; alt lines are synthetic cushions (`line ± k`), not listed market rungs. Any calibration gain therefore only describes the **shape accuracy of this main-line-to-alt translation**, not an edge over a Kalshi alt ask or after fees. The 822,305 rung rows are strongly dependent within games/players (up to 14 rungs per main-line row; 874 game clusters are the real unit), the panel is exposed, and the 2-parameter Platt in look 1 can overfit fold-level shape. Known descriptive round 536 calibration bands show the proxy only slightly above realized hit rates in the 0.80–0.95 region, so any expected Brier gain is order 0.00002–0.0001. **No promotion in any case.**

## Data (read-only; outcome-free counts verified this round)

- **Source:** `research/runpod_gpu/batch14_build/data/fs_nba_base.parquet`, sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07` (byte-identical Agent37 copy of the canonical `fs_nba_base.parquet`, which is missing locally this round). Verified by `sha256sum` 2026-12-27 ~16:25 PT.
- **Main rows:** 73,943 / 1,297 games; seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); markets `player_points` 19,347, `player_rebounds` 19,146, `player_assists` 18,195, `player_threes` 17,255; `actual` complete integer counts; `nv_over` complete; main `over = 1(actual > line)` matches 73,943/73,943.
- **Alt rungs (long format, one row per `(gid, pid, market, side, k)`):** YES k=1..6: `alt_line_yes_k = line − k`, `p = p_implied_yes_k`, `y = hit_yes_k`; NO k=1..8: `alt_line_no_k = line + k`, `p = p_implied_no_k`, `y = hit_no_k`. Raw alt-line cells: 249,312 YES + 591,544 NO = 840,856. Complete-case filter: `p`, `hit` and `alt_line` non-null and `0 < p < 1` → **822,305 rungs / 1,297 games**: YES 243,145, NO 579,160; seasons 2023-24 263,429 / 2024-25 285,793 / 2025-26 273,083. Dropped 18,551 cells (6,167 YES + 12,384 NO) because `p_implied` is null (hit and alt_line are non-null wherever p is non-null). `p` range: YES [0.346008, 0.999999], NO [0.355436, 0.999999]; 0 values at 0 or 1 after filter; 0 duplicate `(gid, pid, market, side, alt_line)` keys; alt-line structure (`line ∓ k`) and hit definitions (`actual > alt` / `actual < alt`) match 100% on non-null cells (verified in preflight).
- **Test rows (pre-registered expected counts, outcome-free):** pooled all-rung test = **558,876 rungs / 874 games** (fold 1 = 285,793 / 439 games; fold 2 = 273,083 / 435 games). Test counts by market: points 178,718; rebounds 150,557; assists 125,155; threes 104,446.

## Folds (strictly chronological, game-disjoint; same folds as rounds 533/536/565)

- **Fold 1:** train season 2023-24 (263,429 rungs) → test season 2024-25 (285,793 rungs / 439 games).
- **Fold 2:** train seasons 2023-24 + 2024-25 (549,222 rungs) → test season 2025-26 (273,083 rungs / 435 games).
- Assert train/test `gid` sets disjoint in every fold and fold 1 test `gid` set disjoint from fold 2 test `gid` set. Model parameters are fitted on the fold's training seasons only and applied unchanged to that fold's test rows.

## Baselines and challengers (frozen)

- **Baseline (all looks):** the raw panel translation probability `p_raw = p_implied_{side}_k`.
- **Look 1 `look1_all_rungs_platt`** (all sides, all k, all markets): challenger = 2-parameter logistic recalibration `p_cal = sigmoid(a_f + b_f * L)` with `L = logit(clip(p_raw, 1e-6, 1 − 1e-6))`; `(a_f, b_f)` fitted per fold by logistic MLE on **all training alt rungs** of that fold (263,429 / 549,222 rows; tiny ridge 1e-6 on the slope for numerical stability). Test n = **558,876 / 874 games** (fold 1 285,793; fold 2 273,083).
- **Look 2 `look2_yes_band_85_95_shift`** (YES side only, raw `p ∈ [0.85, 0.95)`): challenger = scalar logit shift `p_cal = sigmoid(L + δ_f)`, δ_f fitted per fold by logistic MLE on the fold's **training YES alt rungs with raw p ∈ [0.85, 0.95)** (fold 1 n_train = 16,906; fold 2 n_train = 34,974). Test n = **35,473 / 874 games** (fold 1 18,068; fold 2 17,405).
- **Look 3 `look3_no_band_85_95_shift`** (NO side only, raw `p ∈ [0.85, 0.95)`): same scalar-shift design, δ_f fitted on fold's training NO alt rungs in the band (fold 1 n_train = 31,686; fold 2 n_train = 66,608). Test n = **68,272 / 874 games** (fold 1 34,922; fold 2 33,350).
- Band membership is defined on the **raw baseline probability** (`0.85 <= p_raw < 0.95`) for both training and test rows; the fitted challenger does not change membership. Both band looks fit their own fold-specific shift; no test outcome enters any fit.

## Metrics and inference

- **Primary:** paired test-row Brier difference `ΔBrier = mean[(p_chal − y)^2 − (p_raw − y)^2]` (negative = challenger better) on each look's test rows; each rung weighted equally.
- **Secondary (descriptive):** paired test-row log-loss difference (clip 1e-12).
- **Uncertainty:** game-clustered (`gid`) bootstrap resampling games with replacement, 2,000 replicates, seed base **20261266**, RNG seed `20261266 + look_index` (look 1 → 20261267, look 2 → 20261268, look 3 → 20261269); 95% percentile CI; two-sided bootstrap p `= 2*min((1 + #{Δ*>=0})/(B+1), (1 + #{Δ*<=0})/(B+1))`; Holm step-down across the 3 looks at α = 0.05.
- **Paper-only shape criterion:** a look qualifies only if (a) the ΔBrier 95% CI excludes 0, (b) Holm-adjusted p < 0.05, (c) the same sign of ΔBrier in both folds, and (d) ΔBrier < 0 (challenger better). Any positive-sign significant look is reported as a harmful (worse) calibration shift, not a shape. A CI crossing 0 is reported as no demonstrated difference.
- **Decision rule:** no model, calibrator, blend, threshold or production file is promoted regardless of result; this is an exposed bookmaker-close-proxy panel, not real Kalshi asks and not held-out OOS. Any qualifying look is a paper-only calibration-shape result about the panel's main-line-to-alt translation.

## Descriptive (not registered looks)

Calibration bands of raw test `p_raw` ([0,0.5), [0.5,0.70), [0.70,0.80), [0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,1.0]) with n, mean `p_raw`, mean `p_chal`, realized hit rate and raw-vs-realized gap, overall and by side (including descriptives for the 95%+ band by side); per-fold, per-market, per-side and per-cushion ΔBrier; row-equal-weight sensitivity (average ΔBrier within each `(gid, pid, market)` row then average over rows) and game-equal-weight sensitivity (average within `gid` then average over games); fitted coefficients `(a_f, b_f)` and `δ_f` per fold; max |gradient| per fit; a non-registered quadratic curvature contrast on all rungs (baseline fitted `y ~ 1 + L` vs challenger `y ~ 1 + L + q`, `q = ((L − mu_train)/sd_train)^2` with training-only mu/sd, same folds) with its own descriptive game-cluster bootstrap.

## Guards

- `L` clipped to [1e-6, 1−1e-6] only for numerical logit; no outcome clipping.
- Assert test-row counts match the pre-registered counts; assert y ∈ {0,1}; assert baseline and challenger are scored on identical rows per look; assert train/test gid disjoint; assert every fit converges (max |grad| < 1e-4 for Platt; < 1e-8 for scalar shift; |step| convergence) and predictions finite and strictly in (0,1).
- Assert no NaN in core columns; assert `hit` matches `actual` comparison on 100% of used rungs; assert alt_line = main_line ∓ k on 100%.
- **Off-box compute (CoS-108):** local MemAvailable is below the 3 GiB floor (checked ~16:25 PT); the source parquet is uploaded to Agent37 and the worker builds the long alt table, fits all models and runs all bootstraps off-box via `research/model_researcher/cos108_offload.sh`. Only tiny local merge/verification (JSON and a compact numeric test-prediction parquet) runs on the shared box.

## Registered looks (3; sample id `nba_alt_rung_highprob_calib_fs_wf_2023_2026`, 3 looks, closed)

1. `look1_all_rungs_platt` — all alt rungs (both sides, k=1..6 YES / k=1..8 NO), 558,876 test rows / 874 games; 2-param training-only logistic recalibration vs raw translation; ΔBrier.
2. `look2_yes_band_85_95_shift` — YES alt rungs with raw p ∈ [0.85, 0.95), 35,473 test rows / 874 games; in-band training-only scalar logit shift vs raw translation; ΔBrier.
3. `look3_no_band_85_95_shift` — NO alt rungs with raw p ∈ [0.85, 0.95), 68,272 test rows / 874 games; in-band training-only scalar logit shift vs raw translation; ΔBrier.

**Exposed counts:** 558,876 / 35,473 / 68,272 exposed bookmaker-close-proxy alt-rung test rows; **real-Kalshi comparisons = 0; prospective legs = 0; held-out OOS = 0; clock snapshots = 0; promotions = 0.**

Paper only. No bets, orders, RFQs, spending, Firecrawl use, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
