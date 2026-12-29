# Round 547 — Pre-registration (written before any joint-score or dependence metric)

**Date:** 2026-12-26 PT (~9:15 PM PT)
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). CURRENT 9 and CURRENT 10 are OPEN / WAITING with no new scoreable data; P1–P6 are BLOCKED or DONE (P1 locked BLOCKED and not picked); the Nov 29 holdout has 0 qualifying held-out OOS and round 450 CBB stays sealed; no newly settled post-Dec-25 real-Kalshi slice exists on disk (`research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `data/raw/nba_v2/updates/2026-12-26/` holds completed finals only through `2026-12-25.json`; Dec 26 games are not settled on disk as of 20:57 PT). The primary Dec 16 standing order is **full-season multi-season walk-forward** testing; the 2026-12-26 HARD RULE names **discrete count/copula decompositions** as option (1). This round runs the **first quadrivariate (four-market, 16-cell, same-player) Gaussian copula decomposition** on the multi-season NBA closing-line panel — extending the bivariate same-game copula quadrants of rounds 541–543 and the trivariate same-player copula of round 546 to a coherent 4-leg joint over the 16 over/under cells. New sample id **`quadrivariate_copula_same_player_nba_fs_wf_2023_2026`** (3 planned looks; capacity checked before outcomes: existing 0 / planned 3 / remaining 3).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–546).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 shadow validation and fresh real-Kalshi slice scoring are NOT scoreable this round:** no Dec 26 PT settlement exists on disk (`forward_tracker/results.jsonl` ends `26DEC25`; `data/raw/nba_v2/updates/2026-12-26/` latest daily update is `2026-12-25.json`). Dec 24 was scored by round 540; Dec 25 by rounds 532/534/539; Dec 3–25 heuristic sessions were scored by rounds 544 and 545. Rescoring those violates HARD RULE 2026-12-22 (>20% overlap / zero new settled dates).
- **OPEN Scout leads:** #225 lacks an authenticated prequote bookmaker main-spread source; #397 (NBA teams after OT) and #398 (NFL/NHL discrete-boundary exact masses) have no game-line ladder closing panel on disk; #399 needs live halftime prices; #400 NCAAB KenPom experience holdout starts Dec 27. #396 was closed by round 545. #397/#398/#399/#400 have no scoreable fresh settled real-Kalshi cohort this round.
- `research/model_continuous/round_547/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Novelty and prior-look disclosure

- New sample id `quadrivariate_copula_same_player_nba_fs_wf_2023_2026`; `LOOK_LEDGER.jsonl` has **no existing look** on it (`check_planned_looks` returns existing 0 / planned 3 / remaining 3, verified before scoring).
- Round 541 tested the **bivariate** same-player cross-market Gaussian copula (2-market pairs: NBA points/rebounds/assists/threes pairs, NHL points×SOG, NFL receptions×receiving-yards). Round 542 tested **bivariate** cross-player same-market pairs; round 543 **bivariate** cross-player cross-market pairs; round 546 tested the **trivariate** same-player three-market copula (PRA / PRT / PAT / RAT / NFL REC over 8 cells). No prior `model_continuous` round has estimated a **quadrivariate** same-player four-market (points, rebounds, assists, threes) copula or scored the **16-cell** joint distribution.
- Rounds 536/537/538 ran univariate Negative Binomial count decompositions; rounds 531/533/535 ran GBDT residual challengers.
- **No real Kalshi ask is involved.** The comparator (independence baseline) is the product of the four closing bookmaker no-vig main-line probabilities from the same panel. Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS. Historical seasons are already settled and exposed; the same panel was used in rounds 533/536/541/546, but the 4-market complete-quad subset and 16-cell joint are new.
- Pre-registration was written after inspecting only schema, row/column counts, per-market marginal ranges, complete-quad counts, tie/duplicate checks and look capacity. No cell-frequency table, dependence estimate (ρ), Brier, log-loss, or effect-direction metric was computed before this file.

## Data (read-only; no writes outside this round folder and the look ledger)

**Source:** `research/freebuff_runs/fs_nba_base.parquet` — 73,943 rows, 1,297 games, seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); one row per `(gid, pid, market)` at the main half-integer line `line`; `actual` realized count; `nv_over` closing bookmaker no-vig over probability. Preflight: 0 nulls in `line, nv_over, actual`; all `nv_over` in (0,1); 0 duplicate `(gid, pid, market)`; 0 ties `actual == line`; 0 mismatches between `over = 1(actual > line)` and source `over` flag across all 73,943 rows.

**Quad construction:** within each `(gid, pid, season)`, a quad row requires **all four** markets present: `player_points` (p1), `player_rebounds` (p2), `player_assists` (p3), `player_threes` (p4), in that fixed order. `y_i = 1(actual_i > line_i)`, marginal `p_i` = that market's closing no-vig main-line probability. The 16-cell outcome is indexed by `cell = 8*y1 + 4*y2 + 2*y3 + y4` (0 = all under, 15 = all over).

**Complete quad rows (preflight, metadata only):**

| Season | Quad rows | Games |
|---|---:|---:|
| 2023-24 | 5,474 | 423 |
| 2024-25 | 5,710 | 437 |
| 2025-26 | 5,186 | 434 |
| **Total** | **16,370** | **1,294** |

- 0 duplicate `(gid, pid)` quad rows; 0 ties `actual == line` across the 4×16,370 = 65,480 market-quad cells; 0 `gid` overlap between seasons.
- Marginal `nv_over` ranges: points [0.3087, 0.7099], rebounds [0.3400, 0.6613], assists [0.2883, 0.6984], threes [0.0507, 0.6984].
- **Test rows (folds 1–2):** 10,896 quads / **871 unique games** (fold 1 = 2024-25: 5,710 / 437 games; fold 2 = 2025-26: 5,186 / 434 games). Training rows: fold 1 = 5,474 (2023-24); fold 2 = 11,184 (2023-24 + 2024-25). Train/test game-disjoint (0 shared `gid`).

## Model and folds

- **Chronological folds (game-disjoint; same folds as rounds 536–546):** fold 1 train 2023-24 → test 2024-25; fold 2 train 2023-24 + 2024-25 → test 2025-26.
- **Baseline:** independence product of the four closing marginals on the 16 over/under cells.
- **Challenger:** quadrivariate Gaussian copula anchored at the same four marginals with latent 4×4 correlation matrix `R`. The 6 pairwise correlations `ρ_ij ∈ [−0.95, 0.95]` are fitted by training-only bivariate Gaussian-copula MLE (composite pairwise likelihood); `R` assembled from them; nearest-correlation projection only if `R` is not positive definite (projection count and raw min eigenvalue reported). No test outcome enters any `ρ`.
- **Scores:** 16-cell joint Brier `Σ_c (P_c − Y_c)^2`; joint log-loss `−log clip(P_realized, 1e-6, 1−1e-6)`; all-4-over event Brier `(P(cell 15) − 1{cell=15})^2`. Negative Δ = copula better than independence.
- **4D normal CDF:** SciPy 1.18 `multivariate_normal.cdf` (Genz randomized-QMC, deterministic fixed-seed `rng`), `abseps=1e-5`, `releps=0`, `maxpts=4000`, computed per orthant cell on its sign-flipped correlation matrix; cell probabilities clipped to [0,1] and normalized to sum 1 only if needed (clip count + max sum error reported). Preflight vs high-precision (`abseps=1e-10`, `maxpts=200000`) in the worker/verifier.
- **Off-box execution (CoS-108):** all heavy scoring runs on Agent37 via `research/model_researcher/cos108_offload.sh` upload of `fs_nba_base.parquet` only (never a protected DB); sharded across sandboxes by deterministic test-row index modulo shard count; local host only merges shard JSON outputs, runs the small cluster bootstrap, registers looks and writes the report.

## Registered looks (3; all pre-registered)

Primary family: **NBA 4-market quad quadrivariate copula − independence**, pooled over folds 1–2, each quad row weighted equally:

1. `nba_quad4_joint_brier_quad_copula_minus_indep` — 16-cell joint Brier difference (preflight n = 10,896 quads / 871 games).
2. `nba_quad4_joint_logloss_quad_copula_minus_indep` — 16-cell joint log-loss difference (preflight n = 10,896 / 871).
3. `nba_quad4_all4over_event_brier_quad_copula_minus_indep` — all-4-over event (cell 1111) Brier difference (preflight n = 10,896 / 871).

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the ratio mean Δ (cluster sums / cluster counts), seed 20261247, 95% percentile CI; raw two-sided normal-approx p from bootstrap SD; Holm adjustment across the 3 looks.

**Descriptive only (NOT registered looks):**
- Split by fold (fold 1 / fold 2) for each look with game-cluster bootstrap.
- Game-equal sensitivity: per-game mean Δ, then average over games with game bootstrap.
- At-least-3-of-4-over event Brier Δ.
- Realized 16-cell frequencies vs independence / copula implied mean cell probabilities.
- Per-market marginal calibration (realized over rates vs mean no-vig marginals) to show both models leave marginal miscalibration unfixed.
- Fitted 6 pairwise ρ values and raw min eigenvalue per fold; descriptive comparison with round 546's trivariate ρ on the overlapping 3-market pairs (quad-complete subset differs from triple-complete).
- Training-empirical constant cell-frequency baseline.

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- The quadrivariate copula would be a **paper-only shape result** only if a registered look has ΔCI strictly below 0 AND Holm p ≤ 0.05 (copula better than independence), with the same sign in every fold of that sample; for the joint Brier/log-loss looks, the same sign must also hold in the descriptive counterpart joint score.
- Any CI crossing 0 is reported as no demonstrated difference; CI above 0 as significantly worse.
- **Interpretation guard:** the independence baseline is the product of four marginal bookmaker no-vig probabilities, **not** a real joint same-game-parlay (SGP), bookmaker joint, or Kalshi combo quote. A copula win over independence would only show that bookmaker marginals for four markets on the same player are not jointly coherent under independence; it does not establish an edge over any joint market price, any real Kalshi ask, or any executable bet.

## Counts expected and files

All scored rows are **exposed historical bookmaker-close proxy quad-rows**: **0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions.** Files: `PREREG.md`, `score_round547_worker.py` (Agent37), `merge_round547.py` (local merge + look registration), `result.json`, `verify_round547.py`, `verification.json`, `REPORT.md`.
