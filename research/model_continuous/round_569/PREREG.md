# Round 569 pre-registration — full-season multi-season walk-forward test of same-player cross-market closing-probability context on NBA closing no-vig main-line prop probabilities

**Written:** 2026-12-27 ~19:55 PT, before any fit, before any outcome metric, and before reading the off-box preflight counts.
**Sample id:** `nba_crossmarket_sameplayer_calib_fs_wf_2023_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing-order primary — full-season multi-season walk-forward test of a new model class. CURRENT 9 remains OPEN / WAITING (no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`). CURRENT 10 remains OPEN / WAITING (no eligible live-clock capture; the Nov 29 holdout check stays WAITING with held-out OOS = 0). P1 is locked BLOCKED and not picked; P2 DONE/BLOCKED; P3–P6 BLOCKED.

No fresh never-scored settled real-Kalshi slice exists this round: `research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT, max settled ticker date code `26DEC25`; `research/strategy_lab/chalk_capture/data/settled.jsonl` max date code `26DEC26` (scored by rounds 549/550/554/555); the 2026-12-27 PT slate has not settled. `research/forward_tracker/log.jsonl` (mtime 2026-12-27 17:11 PT) contains `26DEC27` pregame quote rows but no settled Dec 27 outcomes yet, so no real-Kalshi comparison is scoreable. The round-568 lead says to wait for the first fresh settled Dec 27+ PT slice and not to rerun the hierarchical player random-intercept class or add another exposed single-factor main-line look. This round tests a **new model class** (cross-market conditional calibration) instead.

## Hypothesis and prior-exposure disclosure

**New model class (cross-market closing-probability context, not a new feature column):** each closing no-vig main-line row (`gid`, `pid`, `market`) sits alongside the same player's other three markets in the same game. Question: does the **same player's other-market closing no-vig probabilities in the same game** add out-of-season residual calibration information about this market's over/under outcome beyond the row's own closing probability and line?

- This is **not** a new data source and **not** a new hand-collected factor. It uses only `nv_over` values already present on other rows of the same `(gid, pid)` in the same pre-game closing panel.
- Prior rounds that used cross-market information: rounds 541–543 (cross-market / cross-player **joint** copula dependence for 16-cell / pair joint scores vs the independence product), rounds 546–548 (same-player trivariate/quadrivariate/conditional copulas, **joint** scores). **No prior round in this loop** tested cross-market closing probabilities as **additive single-market conditional-calibration features** on the main-line residual baseline. `LOOK_LEDGER.jsonl` has 0 looks on the new sample id (`look_ledger.look_count('nba_crossmarket_sameplayer_calib_fs_wf_2023_2026')` = 0; planned 3 looks).
- **Lead counterargument (pre-registered):** the comparator is the sharp closing no-vig bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed. Other-market closing probabilities are already correlated with the own-market probability (round 547 found NBA points×threes ρ≈0.71), so most cross-market signal is already in `logit(nv_over)`; the residual gain is likely tiny (order ≤0.0005 Brier) or null. A two-sided test.

**Prior exposure:** the `fs_nba_base.parquet` closing bookmaker-close-proxy panel (73,943 rows / 1,297 games, sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`) was already used by rounds 533, 536, 541–548, 552, 556–568 (same 49,231 exposed test rows / 874 games; baseline pooled Brier 0.244839, LL 0.682634, hit 0.477240 vs mean baseline p 0.474199 as documented in rounds 560–568). **No real-Kalshi ask is used here.**

## Data (read-only parquet, byte-identical Agent37 build copy)

`research/runpod_gpu/batch14_build/data/fs_nba_base.parquet` (sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`, 73,943 rows / 1,297 games; seasons 2023-24 24,712 / 2024-25 25,256 / 2025-26 23,975; markets points 19,347, rebounds 19,146, assists 18,195, threes 17,255). Row rules exactly as rounds 552/556–568: drop rows missing `line`, `nv_over` or `actual`; keep `0 < nv_over < 1`; drop integer-line ties (`actual == line`); `y = over = 1(actual > line)`; assert unique `(gid, pid, market)`; assert `gid` maps to exactly one season. Whole file uploaded to Agent37; all reading, asserts, feature construction, fitting, bootstrapping and prediction export run **off-box** (CoS-108).

## Fixed folds (strictly chronological; no test outcome enters any fit or standardization)

- Fold 1: train `2023-24` → test `2024-25` (25,256 test rows / 439 games)
- Fold 2: train `2023-24` + `2024-25` → test `2025-26` (23,975 / 435)

## Models (fitted per fold on training seasons only)

- **Baseline (pooled closing-market logit):** unpenalized logistic MLE
  `y ~ 1 + logit(nv_over) + line`, pooled across all 4 markets, tiny numerical ridge 1e-6 on slopes only — exactly the rounds 560–568 baseline (must reproduce Brier 0.244839, LL 0.682634, hit 0.477240).
- **Challenger (cross-market same-player conditional calibration):** baseline linear predictor **plus** market-aligned cross-market features per row `i` of market `m` in game `gid` for player `pid`. For each of the four markets `m' ∈ {player_points, player_rebounds, player_assists, player_threes}`:
  - `x_{i,m'} = (logit(nv_over_{j}) − μ_{fold,m'}) / σ_{fold,m'}` if `m' ≠ m` and the same `(gid, pid, m')` row `j` exists in the panel, else `0`,
    where `μ_{fold,m'}`, `σ_{fold,m'}` are the mean and population sd of `logit(nv_over)` for rows of market `m'` in the **training seasons of that fold only** (so no test outcome and no test-row distribution enters standardization).
  - A missing-indicator dummy `d_{i,m'} = 1` if `m' ≠ m` and the same `(gid, pid, m')` row is absent, else `0`.
  - Total challenger design matrix: 11 columns = `[1, logit(nv_over_own), line_own, x_{i,points}, x_{i,rebounds}, x_{i,assists}, x_{i,threes}, d_{i,points}, d_{i,rebounds}, d_{i,assists}, d_{i,threes}]`, fit by unpenalized logistic MLE with the same 1e-6 ridge on all slopes (intercept unpenalized). Predicted test probability `sigmoid(η)`. (The row's own-market `x` and `d` entries are structurally 0.)
  - **Leakage guard (mandatory assert in the worker):** the lookup key is exactly `(gid, pid, market)`; each row's own market is never used as an "other" market; cross-market values are the closing `nv_over` of the other market row only (never `actual`/`over`); every lookup is asserted to find the exact same `gid` and `pid`.
- **Descriptive only (not a registered look):** challenger with only 3 other-market logits (no missing dummies); per-market and per-fold scores; Δlog-loss; calibration deciles; share of test rows with 3/2/1/0 other markets present; fitted coefficients.

## Looks (pre-registered family size 3; Holm at α = 0.05)

1. `look1_pooled_all_markets_dBrier` — all 4 markets pooled, both folds (primary).
2. `look2_scoring_markets_dBrier` — points + threes pooled test rows.
3. `look3_non_scoring_markets_dBrier` — rebounds + assists pooled test rows.

ΔBrier = mean[(p_challenger − y)² − (p_baseline − y)²] on pooled test rows; **negative = challenger better**. Inference: 2,000-replicate **game-cluster (`gid`) bootstrap** percentile 95% CI and two-sided p, seed **20261269**; Holm across the 3 looks. **Shape criterion** = CI excludes 0 AND Holm p < 0.05 AND both folds same sign AND ΔBrier < 0.

**Decision:** nothing is promoted. Production code, models, gates and daemons are untouched. Any look meeting the shape criterion is only a paper-only candidate for a fresh real-Kalshi cohort, not an edge over any executable price.

## Counts to expect (outcome-free; confirmed in preflight before scoring)

Pooled test 49,231 rows / 874 games; fold 1 25,256 / 439 games, fold 2 23,975 / 435 games; scoring 24,464 rows; non-scoring 24,767 rows; test markets points 12,957 / rebounds 12,719 / assists 12,048 / threes 11,507. Preflight also reports outcome-free cross-market coverage (share of rows with 3/2/1/0 other markets present) in `preflight_569.json`.

## Off-box compute (CoS-108)

Preflight and scoring run on Agent37 via `research/model_researcher/cos108_offload.sh` (`--input research/runpod_gpu/batch14_build/data/fs_nba_base.parquet`, `--pip numpy --pip pandas --pip pyarrow`, 1 shard, memory 8 GB, timeout 1800 s). No heavy Python job runs locally. Local work is limited to the bash controller, JSON merge, streaming verification and markdown writing.

## Preflight counts (appended ~20:00 PT after the outcome-free off-box preflight job, before any model fit or outcome metric)

Agent37 batch `b07600e785364b5ab4f22fbff2c4c501` (1 shard, cost $0.00127123, job 4.7 s; 243 s wall incl. upload/setup). See `preflight_569.json`.

- Source: sha256 `c19cd1c2…` matches; raw rows 73,943, 0 dropped for missing, 0 integer-line ties; **73,943 rows / 1,297 games**; seasons 2023-24 24,712 / 2024-25 25,256 / 2025-26 23,975 (games 423 / 439 / 435); markets assists 18,195, points 19,347, rebounds 19,146, threes 17,255; `nv_over` range 0.0507–0.7099; 569 players; 19,498 player-game pairs.
- **Cross-market same-player coverage (all rows):** 3 other markets present 65,480 (88.6%), 2 present 7,254 (9.8%), 1 present 998 (1.3%), 0 present 211 (0.3%).
- Fold 1 (train 2023-24 → test 2024-25): train 24,712 / test 25,256 / 439 games; test other-market coverage {0: 87, 1: 250, 2: 2,079, 3: 22,840}; test markets assists 6,302 / points 6,560 / rebounds 6,468 / threes 5,926. Training-only standardization sd: points 0.09296, rebounds 0.19549, assists 0.28955, threes 0.37268 (logit units).
- Fold 2 (train 2023-24 + 2024-25 → test 2025-26): train 49,968 / test 23,975 / 435 games; test other-market coverage {0: 102, 1: 570, 2: 2,559, 3: 20,744}; test markets assists 5,746 / points 6,397 / rebounds 6,251 / threes 5,581. Training-only standardization sd: points 0.09046, rebounds 0.19693, assists 0.28622, threes 0.38861.
- Pooled test: **49,231 rows / 874 games** across the 2 folds; test other-market coverage {0: 189, 1: 820, 2: 4,638, 3: 43,584}; test rows with any missing other market 5,647 (11.47%: 189 with none, 820 with one, 4,638 with two).
