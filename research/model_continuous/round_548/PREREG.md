# Round 548 — Pre-registration (written before any model fit or joint score)

**Date:** 2026-12-26 PT (~10:20 PM PT)
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). CURRENT 9 and CURRENT 10 are OPEN / WAITING with no new scoreable data; P1–P6 are BLOCKED or DONE (P1 locked BLOCKED and not picked); the Nov 29 holdout has 0 qualifying held-out OOS and round 450 CBB stays sealed; no newly settled post-Dec-25 real-Kalshi slice exists on disk (`research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; Dec 26 NBA games are in progress or ungraded as of 22:00 PT). The primary Dec 16 standing order is **full-season multi-season walk-forward** testing; the 2026-12-26 HARD RULE names **discrete count/copula decompositions** as option (1).

This round runs the **first covariate-conditional same-player Gaussian copula dependence test** on the multi-season NBA and NFL closing-line prop panels: does the latent copula correlation ρ vary with a **pregame closing-line volume covariate** (the anchor market's closing main line), and does conditioning it improve out-of-sample joint scoring over a **constant-ρ copula** on the same marginals? New sample id **`conditional_copula_same_player_fs_wf_2023_2026`** (3 planned looks; capacity checked before outcomes: existing 0 / planned 3 / remaining 3).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–547).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 shadow validation and fresh real-Kalshi slice scoring are NOT scoreable this round:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25`; no `26DEC26` settled ticker rows exist. Dec 24 was scored by round 540; Dec 25 by rounds 532/534/539; Dec 3–25 heuristic sessions were scored by rounds 544 and 545. Rescoring those violates HARD RULE 2026-12-22 (>20% overlap / zero new settled dates).
- **OPEN Scout leads:** #225 lacks an authenticated prequote bookmaker main-spread source; #397 (NBA teams after OT), #398 (NFL/NHL discrete-boundary exact masses), #399 (NBA halftime 3PT luck) have no scoreable fresh settled real-Kalshi cohort this round; #400 NCAAB KenPom experience holdout starts Dec 27; #396 closed by round 545. The 2026-12-26 lead entries for rounds 546/547 (score copula-implied joint vs real Kalshi SGP asks) require a prospective post-Dec-26 quote panel not on disk.
- `research/model_continuous/round_548/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Novelty and prior-look disclosure

- New sample id `conditional_copula_same_player_fs_wf_2023_2026`; `LOOK_LEDGER.jsonl` has **no existing look** on it (existing 0 / planned 3 / remaining 3, verified before scoring).
- Rounds 541–543 tested **constant-ρ bivariate** Gaussian copulas (same-player cross-market, cross-player same-market, cross-player cross-market) vs the **independence product**. Round 546 tested **constant-ρ trivariate** same-player copulas vs independence. Round 547 tested the **constant-ρ quadrivariate** same-player NBA copula vs independence. Rounds 536/537/538 ran univariate Negative Binomial count decompositions; rounds 531/533/535 ran GBDT residual challengers.
- **No prior round has fitted a covariate-conditional copula correlation** or scored a conditional-ρ copula against a constant-ρ copula. The comparator here is the **same copula with constant ρ on the same marginals**, not independence: both models share identical closing no-vig main-line marginals, so any Δ isolates dependence moderation / flexibility of ρ(x).
- **No real Kalshi ask is involved.** Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS. Historical seasons are already settled and exposed; the panels were used in earlier rounds, but the conditional-copula model and conditional-vs-constant comparison are new.
- Pre-registration was written after inspecting only schema, row/column counts, per-market/per-season pair and triple counts, game-disjointness of seasons and look capacity. No correlation estimate, β fit, cell-frequency table, Brier, log-loss, or effect-direction metric was computed before this file.

## Data (read-only; no writes outside this round folder and the look ledger)

### NBA (`research/freebuff_runs/fs_nba_base.parquet`)

- 73,943 rows, 1,297 games (this panel's full count), seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); one row per `(gid, pid, market)` at the main half-integer line `line`; `actual` realized count; `nv_over` closing bookmaker no-vig over probability. Preflight: 0 nulls in `line, nv_over, actual`; all `nv_over` in (0,1); 0 duplicate `(gid, pid, market)`; 0 ties `actual == line`; 0 `over` mismatches (`over == 1(actual > line)`).
- Market counts: player_points 19,347; player_rebounds 19,146; player_assists 18,195; player_threes 17,255.
- **Pair cohort NBA-1 (`player_points` × `player_threes`):** same-player same-game rows with both main lines present: 17,167 total / 1,295 games (2023-24 5,697 / 423; 2024-25 5,897 / 438; 2025-26 5,573 / 434). 0 `gid` overlap between 2024-25 and 2025-26. **Test rows = 11,470 / 872 games** (fold 1 = 2024-25: 5,897 / 438; fold 2 = 2025-26: 5,573 / 434).
- **Triple cohort NBA-2 (`player_points`, `player_rebounds`, `player_assists` in this fixed order):** complete same-player same-game triples: 18,078 total / 1,295 games (2023-24 6,121 / 423; 2024-25 6,252 / 437; 2025-26 5,705 / 435). 0 `gid` overlap between 2024-25 and 2025-26. **Test rows = 11,957 / 872 games** (fold 1 = 6,252 / 437; fold 2 = 5,705 / 435). Matches round 546's PRA triple test count.

### NFL (`research/freebuff_runs/fs_nfl_contracts_features.parquet`)

- Modal-rung rows only (`modal == True`), main line `line`, closing no-vig `market_p` proxy, `actual`, `y = 1(actual > line)`: 16,396 rows / 561 games, seasons 2023 (12,629 total rows), 2024 (13,825), 2025 (14,584); modal markets: player_reception_yds 6,767, player_receptions 6,406, player_rush_yds 3,223. Preflight on modal rows: 0 duplicates `(gid, pid, market)`; 0 nulls in `line, market_p, actual`; all `market_p` in (0,1); 0 ties `actual == line`; 0 `y` mismatches.
- **Pair cohort NFL-1 (`player_receptions` × `player_reception_yds`):** same-player same-game modal rows with both lines present: 6,389 total / 561 games (2023 1,883 / 173; 2024 2,151 / 193; 2025 2,355 / 195). 0 `gid` overlap between 2024 and 2025. **Test rows = 4,506 / 388 games** (fold 1 = 2024: 2,151 / 193; fold 2 = 2025: 2,355 / 195). Matches round 541's REC×RECYDS pair test count.

Outcome definition: `y_i = 1(actual_i > line_i)` for each market in the cohort (main line only; 0 ties in all cohorts).

## Model specification

**Marginals (fixed, identical in both models):** each market's closing bookmaker no-vig main-line probability `p_i` (`nv_over` for NBA, `market_p` for NFL), clipped to [1e-9, 1−1e-9] for numerical inversion only. Counter-cell probability is `1 − p_i`.

**Covariate `x` (pregame, single pre-specified covariate per sport):**
- NBA looks: the **closing points main line** (`line` of the points market in the pair/triple) in points.
- NFL look: the **closing receptions main line** (`line` of the receptions market) in receptions.
- Standardize using **training rows only** within each sport×cohort×fold: `z = (x − mean_train) / sd_train` (sample SD). No test-row statistics are used in standardization.

**Baseline (constant-ρ copula):**
- Bivariate (NBA-1, NFL-1): one correlation `ρ ∈ (−0.95, 0.95)` fitted by training-only bivariate maximum likelihood of the observed 2×2 cell under the Gaussian copula anchored at exact marginals (`minimize_scalar`, bounded, xatol 1e-5) — same construction as round 541/547.
- Trivariate (NBA-2): three pairwise correlations fitted by the same training-only bivariate MLE on PRA-complete training rows, assembled into a 3×3 correlation matrix `R_const` (same construction as round 546). Positive definiteness of `R_const` checked (min eigenvalue); if not PD (≤1e-8), uniform off-diagonal shrinkage `λ = 0.995^k` minimal `k` to reach PD, count reported.

**Challenger (covariate-conditional ρ copula):**
- Bivariate: `ρ(z) = tanh(β0 + β1·z)`; `β = (β0, β1)` fitted by training-only bivariate MLE of the observed 2×2 cell under the same Gaussian copula anchored at the same exact marginals, starting from `(atanh(ρ_const), 0)` (`scipy.optimize.minimize`, L-BFGS-B, bounds (−3, 3) on each β; convergence and gradient reported).
- Trivariate: three pairwise functions `ρ_ij(z) = tanh(β0_ij + β1_ij·z)` for pairs (points×rebounds, points×assists, rebounds×assists), each fitted by training-only pairwise composite MLE on the PRA-complete training rows (same composite objective as round 546's pairwise MLE), then assembled into a per-test-row 3×3 correlation matrix `R_i(z_i)`. Positive definiteness checked for every test row; if any row has min eigenvalue ≤ 1e-8, apply minimal uniform off-diagonal shrinkage `λ = 0.995^k` for that row only and record count and max `k`; no other projection or repair.
- The conditional model **nests** the constant model at `β1 = 0`; it has one extra parameter per pair.

**Joint cell probabilities:**
- Bivariate 4-cell order `[11, 10, 01, 00]` from the bivariate Gaussian copula via the Plackett integral with 24-node Gauss-Legendre quadrature (as round 547), anchored at the exact marginals; probabilities clipped to [0, 1] and renormalized to sum 1; clipped-cell count, max sum error and max marginal recovery error reported.
- Trivariate 8-cell order `[000, 001, 010, 011, 100, 101, 110, 111]` (`idx = 4·y1 + 2·y2 + y3`) from the trivariate Gaussian copula with 192-node outer × 96-node inner Gauss-Legendre quadrature over the conditioning variable (as round 546), generalized to per-row correlation triples `(r12(z_i), r13(z_i), r23(z_i))`; clipped/renormalized the same way; same diagnostics reported.

**Proper scores per test row:** joint Brier = `Σ_cells (p_cell − 1{observed cell})²`; joint log-loss = `−ln p_observed` (clipped at 1e-6 only for log). Δ per row = challenger − baseline (negative = conditional better).

**Folds (chronological, train/test game-disjoint; 0 shared `gid` verified before scoring):**

| Sport | Fold | Test season | Train seasons | Test rows | Test games |
|---|---:|---|---|---:|---:|
| NBA PTS×3PM pair | 1 | 2024-25 | 2023-24 | 5,897 | 438 |
| NBA PTS×3PM pair | 2 | 2025-26 | 2023-24, 2024-25 | 5,573 | 434 |
| NBA PRA triple | 1 | 2024-25 | 2023-24 | 6,252 | 437 |
| NBA PRA triple | 2 | 2025-26 | 2023-24, 2024-25 | 5,705 | 435 |
| NFL REC×RECYDS pair | 1 | 2024 | 2023 | 2,151 | 193 |
| NFL REC×RECYDS pair | 2 | 2025 | 2023, 2024 | 2,355 | 195 |

## Registered looks (3; all exposed bookmaker-close proxy)

1. `nba_pts_x_3pm_biv_joint_brier_cond_minus_const` — 4-cell joint Brier Δ (conditional − constant), test rows 11,470 / 872 games.
2. `nba_pra_trivar_joint_brier_cond_minus_const` — 8-cell joint Brier Δ (conditional − constant), test rows 11,957 / 872 games.
3. `nfl_rec_x_recyds_biv_joint_brier_cond_minus_const` — 4-cell joint Brier Δ (conditional − constant), test rows 4,506 / 388 games.

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the ratio mean Δ (cluster sums / cluster counts), seed 20261248, 95% percentile CI; raw two-sided normal-approx p from bootstrap SD; Holm adjustment across the 3 looks. CI guard as in prior rounds if needed (CI must strictly contain the estimate; report if adjusted).

**Descriptive only (NOT registered looks):**
- Split by fold (fold 1 / fold 2) for each registered Δ with game-cluster bootstrap.
- Game-equal sensitivity: per-game mean Δ, then average over games with game bootstrap.
- Joint log-loss Δ (same bootstrap) for each cohort.
- Fitted β coefficients per fold×pair; implied ρ at `z = −2, 0, +2` (and the training z-range); constant ρ per fold×pair; min eigenvalue and any repair counts for `R_const` and per-row `R_i(z_i)`.
- Realized over rates vs mean no-vig marginals for each market in test rows (shows both models share the same marginal calibration).
- Sensitivity: bivariate NBA PRA triple pair fits vs round 546's constant pair ρ on the same training rows (expected identical for constant fits on the PRA subset — round 546 fit on triples; this is a reproduction check, not a look).

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- A registered look is a **paper-only shape result** only if its Δ 95% CI is strictly below 0 AND Holm p ≤ 0.05 (conditional ρ better than constant ρ), with the same negative sign in every fold of that sample; for the joint Brier looks, the descriptive joint log-loss Δ should also be negative.
- Any CI crossing 0 is reported as **no demonstrated difference**; CI strictly above 0 as **significantly worse**.
- **Interpretation guard:** the comparator is the same copula with a constant ρ on the same closing marginals, **not** a real joint/SGP quote. A conditional-ρ win would only show that dependence moderates with the anchor line; a null would show that a single constant ρ per pair is adequate on this panel. Neither establishes an edge over any executable price, any real Kalshi ask, or any joint market quote.

## Counts expected and files

All scored rows are **exposed historical bookmaker-close proxy rows**: **0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions.** Files: `PREREG.md`, `score_round548_worker.py` (Agent37), `merge_round548.py` (local merge + look registration), `result.json`, `verify_round548.py`, `verification.json`, `REPORT.md`.
