# Round 568 pre-registration — full-season multi-season walk-forward test of a hierarchical player-level random-intercept calibration model on closing no-vig main-line NBA prop probabilities

**Written:** 2026-12-27 ~18:45 PT, before any fit, before any outcome metric, and before reading the off-box preflight counts.
**Sample id:** `nba_player_random_intercept_calib_fs_wf_2023_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing-order primary — full-season multi-season walk-forward test of a new model class. CURRENT 9 remains OPEN / WAITING (no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`). CURRENT 10 remains OPEN / WAITING (no eligible live-clock capture; the Nov 29 holdout check stays WAITING with held-out OOS = 0). P1 is locked BLOCKED and not picked; P2 DONE/BLOCKED; P3–P6 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round: `research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT (max ticker date code `26DEC25`); `research/strategy_lab/chalk_capture/data/settled.jsonl` max ticker date code `26DEC26` (scored by rounds 549/550/554/555); Dec 27+ outcomes stay locked by the holdout rule. The round-567 lead itself says not to add another exposed single-factor main-line look, so this round tests a **new hierarchical model class** instead of another single factor.

## Hypothesis and prior-exposure disclosure

**New model class (not a new feature column): a partial-pooling player-level residual calibration.** Rounds 556–564 and 567 added single strictly-prior context factors as additive-logit terms on the same pooled closing no-vig main-line baseline and got 11 straight nulls. Rounds 533 (GBDT), 541–548 (copulas), 552 (scalar logit shift) and 565 (quadratic logit curvature) tested other model classes. **No prior round in this loop (searched all `research/model_continuous/round_*/PREREG.md` and `REPORT.md`) tested group-level random intercepts / hierarchical (partial-pooling) residual calibration, and `LOOK_LEDGER.jsonl` has 0 looks on the new sample id (`check_planned_looks`: existing 0 / planned 3 / remaining 3).**

Question: does the closing no-vig bookmaker consensus (`nv_over`) show **persistent player-specific over/under miscalibration** — i.e. after fitting the pooled baseline `y ~ 1 + logit(nv_over) + line` on training seasons, does a hierarchically shrunk player×market random intercept fitted on earlier seasons improve out-of-season Brier score on the same rows? Two-sided: a player's consensus over probabilities could be persistently too high or too low (over/under-priced), and partial pooling shrinks each player estimate toward zero by its own prior variance (λ chosen on training data only).

Prior exposure: the `fs_nba_base.parquet` closing bookmaker-close-proxy panel was already used by rounds 533, 536, 541–548, 552, 556–567 (same 73,943 rows / 1,297 games; 49,231 exposed bookmaker-close-proxy test rows / 874 games; baseline pooled Brier 0.244839, LL 0.682634, hit 0.477240 vs mean baseline p 0.474199 as documented in rounds 560–567). The comparator is the **sharp closing bookmaker consensus, not a Kalshi ask or executable price**. The player identity (`pid`) is only a grouping key here; it is not a panel feature column, and no outcome, current-game or post-game column is used as a predictor. **No real-Kalshi ask is used here.**

## Data (read-only parquet, byte-identical Agent37 build copy)

`research/runpod_gpu/batch14_build/data/fs_nba_base.parquet` (sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`, 73,943 rows / 1,297 games; seasons 2023-24 24,712 rows, 2024-25 25,256, 2025-26 23,975; markets player_points 19,347, player_rebounds 19,146, player_assists 18,195, player_threes 17,255). Row rules exactly as rounds 552/556–567: drop rows missing `line`, `nv_over` or `actual`; keep `0 < nv_over < 1`; drop integer-line ties (`actual == line`); `y = over = 1(actual > line)`; assert unique `(gid, pid, market)`; assert `gid` maps to exactly one season.

The whole file is uploaded to Agent37 and all reading, integrity asserts, data preparation, fitting, bootstrapping and prediction export run **off-box** (CoS-108; local MemAvailable is below the 3 GiB floor this round and only the tiny bash/JSON controller runs locally).

## Fixed folds (strictly chronological; no test outcome enters any fit, λ or threshold)

- Fold 1: train `2023-24` → test `2024-25` (25,256 test rows / 439 games)
- Fold 2: train `2023-24` + `2024-25` → test `2025-26` (23,975 test rows / 435 games)

## Models (fitted per fold on training seasons only)

- **Baseline (pooled closing-market logit):** unpenalized logistic MLE
  `y ~ 1 + logit(nv_over) + line`, fitted on all 4 markets pooled on the training seasons (same baseline as rounds 564/567; tiny numerical ridge 1e-6 on slopes only).
- **Challenger (hierarchical player×market random-intercept calibration):**
  `η_i = β0 + β1·logit(nv_over_i) + β2·line_i + b_{g(i)}`, where group `g(i) = (pid, market)` and `b_g ~ N(0, 1/λ)` implemented as the L2 penalty `(λ/2)·Σ_g b_g²` on the group intercepts only (the three fixed-effect coefficients β are unpenalized apart from the 1e-6 numerical ridge). Predicted test probability `sigmoid(η)`; test rows whose group was not seen in training get `b_g = 0`.
  - **λ is chosen on training seasons only**, per fold, from the fixed grid `Λ = {10, 25, 50, 100, 200, 400, 800}` (prior sd `1/√λ` from 0.316 down to 0.035 logit) by maximizing the **Laplace-approximated log marginal likelihood** of the penalized model on the training rows:
    `log p(y_train | λ) ≈ ℓ(θ̂) − (λ/2)Σ_g b̂_g² + (K/2)log(2π) − 0.5·log det(XᵀWX + P)`,
    where `ℓ` is the training log-likelihood at the penalized MLE, `XᵀWX + P` is the negative Hessian of the penalized log posterior, `K = 3 + G_train` (constant across λ, so only `ℓ − (λ/2)Σ b̂² − 0.5·log det` decides), `W = diag(p(1−p))` at θ̂, and `P = diag(0,0,0, λ,…,λ)`. The determinant is computed exactly by block factorization (`D` diagonal for the group block).
  - Fit algorithm: Newton/IRLS with exact Schur-complement step (`A = FᵀWF` 3×3, `B = FᵀWZ` 3×G, `D = ZᵀWZ + λI` diagonal); step-size halving if penalized log posterior does not improve; convergence when max |grad| < 1e-8 or parameter step < 1e-12; max 200 iterations.
  - **Descriptive only (not a registered look):** the same challenger with player-only grouping `g = pid` (shared across markets), λ selected the same training-only way.

## Three pre-registered looks (family size 3; Holm at α = 0.05)

Each look compares the challenger to the baseline on the **same test rows**; ΔBrier = `mean[(p_challenger − y)² − (p_baseline − y)²]` pooled over both folds, **negative = challenger better**:

1. `look1_pooled_all_markets_dBrier` — all 4 markets pooled (primary).
2. `look2_scoring_markets_dBrier` — points + threes pooled.
3. `look3_non_scoring_markets_dBrier` — rebounds + assists pooled.

**Inference:** 2,000-replicate **game-clustered (`gid`) bootstrap** percentile 95% CI for each look's pooled test-row mean ΔBrier (seed `20261268`); two-sided bootstrap p `= 2·min((1 + #{Δ* ≥ 0})/(B+1), (1 + #{Δ* ≤ 0})/(B+1))`; Holm step-down across the 3 looks at α = 0.05 (nulls included at p = 1).

**Paper-only shape criterion for a "shape" claim:** a look must have (a) CI excluding 0, (b) Holm-adjusted p < 0.05, (c) the same sign of ΔBrier in both folds, and (d) negative ΔBrier (challenger better).

**Descriptive only (not verdict):** Δlog-loss (same bootstrap); per-market and per-fold Brier/log-loss and ΔBrier; chosen λ per fold and Laplace log marginal per λ; counts of distinct training groups / test groups / unseen-group test rows; decile-band calibration descriptives (mean predicted p vs realized y) for baseline and challenger; player-only grouping challenger; count of groups shrunk to |b̂| < 1e-6.

**Leakage guards:** strictly disjoint train/test seasons per fold; group intercepts, β and λ fitted on training seasons only; unseen test groups forced to b = 0; assert the baseline prediction is identical for rows used by all looks; assert finite probabilities in (0,1) and test counts equal the fixed fold sizes (25,256 + 23,975 = 49,231; points 12,957, rebounds 12,719, assists 12,048, threes 11,507 test rows as in round 533); assert convergence for every fit.

**No promotion** regardless of outcome: this is a bookmaker-close-proxy calibration test, not a real-Kalshi or executable-price test. Any positive result is a paper-only lead for a later frozen test against real Kalshi asks on a fresh cohort.

## Outcome metric expected counts (preflight, outcome-free)

To be appended after the light off-box preflight job, before any model fit or outcome metric. See `preflight_568.json`.

## Off-box compute (CoS-108)

Preflight and scoring run on Agent37 via `research/model_researcher/cos108_offload.sh` (`--input research/runpod_gpu/batch14_build/data/fs_nba_base.parquet`, `--pip numpy --pip pandas --pip pyarrow`, 1 shard, memory 8 GB, timeout 1800 s). No heavy Python job runs locally. Local work is limited to the bash controller, JSON merge, streaming verification and markdown writing.

Appended ~18:56 PT after the off-box outcome-free preflight job (Agent37 batch `7kz3dh56gw`, 1 shard, cost $0.00148311, job 3.7 s), before any model fit or outcome metric. See `preflight_568.json`.

- Source: sha256 `c19cd1c2…` matches; raw rows 73,943, 0 dropped for missing, 0 integer-line ties; **73,943 rows / 1,297 games**; seasons 2023-24 24,712 / 2024-25 25,256 / 2025-26 23,975 (games 423 / 439 / 435); markets assists 18,195, points 19,347, rebounds 19,146, threes 17,255; `nv_over` range 0.0507–0.7099.
- Grouping: **569 distinct players**; **2,186 distinct player×market groups** (rows per group min 1, median 26, max 133, mean 33.83); player-only groups 569 (min 1, median 96, max 520, mean 129.95).
- Fold 1 (train 2023-24 → test 2024-25): train 24,712 rows / 1,606 player×market groups / 415 players; test 25,256 rows / 439 games / 1,581 test player×market groups (1,241 seen in train); **3,122 test rows (12.36%) in unseen player×market groups** (3,087 in unseen players); test markets 6,302 assists / 6,560 points / 6,468 rebounds / 5,926 threes.
- Fold 2 (train 2023-24 + 2024-25 → test 2025-26): train 49,968 rows / 1,946 player×market groups / 507 players; test 23,975 rows / 435 games / 1,519 test groups (1,279 seen in train); **2,660 test rows (11.09%) in unseen player×market groups** (2,605 in unseen players); test markets 5,746 assists / 6,397 points / 6,251 rebounds / 5,581 threes.
- Pooled test: **49,231 rows / 874 games** across the 2 folds; unseen-group test rows 5,782 (11.74% of test rows).
