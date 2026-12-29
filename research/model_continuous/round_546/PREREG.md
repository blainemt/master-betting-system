# Round 546 — Pre-registration (written before any joint-score or dependence metric)

**Date:** 2026-12-26 PT (~7:45 PM PT)
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). CURRENT 9 and CURRENT 10 are OPEN / WAITING with no new scoreable data; P1–P6 are BLOCKED or DONE (P1 locked BLOCKED and not picked); the Nov 29 holdout has 0 qualifying held-out OOS and round 450 CBB stays sealed; no newly settled post-Dec-25 real-ask slice exists on disk (`research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `data/raw/nba_v2/updates/2026-12-26/` holds completed finals only through 2026-12-25 PT; Dec 26 games are not settled on disk). The primary Dec 16 standing order is **full-season multi-season walk-forward** testing; the 2026-12-26 HARD RULE names **discrete count/copula decompositions** as option (1). This round runs the **first trivariate (three-market, same-player) Gaussian copula decomposition** on the multi-season NBA and NFL closing-line panels — extending the bivariate same-game copula quadrants of rounds 541–543 (same-player cross-market, cross-player same-market, cross-player cross-market) to a coherent 3-leg joint over the 8 over/under cells. New sample id **`trivariate_copula_same_player_fs_wf_2023_2026`** (3 planned looks; capacity checked before outcomes: existing 0 / planned 3 / remaining 3).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–545).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 shadow validation and fresh real-Kalshi slice scoring are NOT scoreable this round:** no Dec 26 PT settlement exists on disk (`forward_tracker/results.jsonl` ends `26DEC25`; `data/raw/nba_v2/updates/2026-12-26/` latest daily update is `2026-12-25.json`; `strategy_lab/chalk_capture/data/settled.jsonl` max date code is `26DEC25`). Dec 24 was scored by round 540; Dec 25 by rounds 532/534/539; Dec 3–25 heuristic sessions were scored by rounds 544 and 545. Rescoring those violates HARD RULE 2026-12-22 (>20% overlap / zero new settled dates).
- **OPEN Scout leads:** #225 (CBB underdog cushion × prequote main-spread size) still lacks an authenticated prequote bookmaker main-spread source; #397 (NBA teams after OT) has no full-season NBA game-line closing panel on disk; #398 (NFL/NHL discrete-boundary exact masses) likewise needs a game-line ladder panel; #399 needs live halftime prices; #400 NCAAB KenPom experience holdout starts Dec 27. #396 was closed by round 545.
- `research/model_continuous/round_546/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Novelty and prior-look disclosure

- New sample id `trivariate_copula_same_player_fs_wf_2023_2026`; `LOOK_LEDGER.jsonl` has **no existing look** on it (verified before scoring).
- Round 541 tested the **bivariate** same-player cross-market Gaussian copula on 2-market pairs (NBA points/rebs/assists/threes pairs, NHL points×SOG, NFL receptions×receiving-yards). Round 542 tested **bivariate** cross-player same-market pairs. Round 543 tested **bivariate** cross-player cross-market pairs. No prior `model_continuous` round has estimated a **trivariate** same-player three-market copula or scored the 8-cell joint distribution.
- Rounds 536/537/538 ran univariate Negative Binomial count decompositions; rounds 531/533/535 ran GBDT residual challengers. This is the first 3-market coherent copula joint.
- **No real Kalshi ask is involved.** The comparator (independence baseline) is the product of the three closing bookmaker no-vig main-line probabilities from the same panel. Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS. Historical seasons are already settled and exposed.
- Pre-registration was written after inspecting only schema, row/column counts, per-market marginal ranges/counts, complete-triple counts and tie checks. No cell-frequency table, dependence estimate (ρ), Brier, log-loss, or effect-direction metric was computed before this file.

## Data (read-only; no writes outside this round folder and the look ledger)

1. **NBA** `research/freebuff_runs/fs_nba_base.parquet` — 73,943 rows, 1,297 games, seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); one row per `(gid, pid, market)` at the main half-integer line `line`; `actual` realized count; `nv_over` closing bookmaker no-vig over probability (0 nulls; all rows in (0,1)); `over = 1(actual > line)` verified to match all 73,943 rows; 0 ties `actual == line`; 0 duplicate `(gid, pid, market)`.
2. **NFL** `research/freebuff_runs/fs_nfl_contracts_features.parquet` — 41,038 rows, 561 games, seasons 2023/2024/2025; use `modal == True` main-line rows only (16,396 rows); `market_p` main-line closing probability (0 nulls, all rows in (0,1)); `line` (= `modal_line`); `actual`; `y = 1(actual > line)` verified to match all 16,396 modal rows; 0 ties `actual == line`; 0 duplicate `(gid, pid, market)`.

**Triple construction:** within each game, a triple is one `(gid, pid, season)` player-game for which **all three** specified markets have a valid row. Markets are ordered canonically as listed below; `y_i = 1(actual_i > line_i)` and marginal `p_i` is that market's closing no-vig main-line probability. The 8-cell outcome is indexed by `cell = 4*y_1 + 2*y_2 + y_3` (cell order: `(under,under,under)=0`, `(under,under,over)=1`, `(under,over,under)=2`, `(under,over,over)=3`, `(over,under,under)=4`, `(over,under,over)=5`, `(over,over,under)=6`, `(over,over,over)=7`). Note this order is the binary pattern; the model outputs cells in this same order.

**Triples per combo / season (preflight, metadata only):**

| Sport | Markets (fixed order) | 2023-24 / 2023 | 2024-25 / 2024 | 2025-26 / 2025 | Total |
|---|---|---:|---:|---:|---:|
| NBA | points, rebounds, assists (PRA) | 6,121 (423 g) | 6,252 (437 g) | 5,705 (435 g) | 18,078 (1,295 g) |
| NBA | points, rebounds, threes (PRT) | 5,686 | 5,832 | 5,497 | 17,015 |
| NBA | points, assists, threes (PAT) | 5,478 | 5,737 | 5,208 | 16,423 |
| NBA | rebounds, assists, threes (RAT) | 5,483 | 5,712 | 5,187 | 16,382 |
| NFL | receptions, reception_yds, rush_yds (REC) | 479 (173 g) | 611 (192 g) | 649 (194 g) | 1,739 (559 g) |

(all NBA combos share the same 4 markets; a player-game can appear in up to 4 combos, which is handled by game clustering below.)

## Folds (strictly chronological, game-disjoint; same folds as rounds 536–543)

- **NBA:** Fold 1 train 2023-24 → test 2024-25; Fold 2 train 2023-24 + 2024-25 → test 2025-26.
- **NFL:** Fold 1 train 2023 → test 2024; Fold 2 train 2023 + 2024 → test 2025.
- Assert train/test `gid` sets are disjoint in every fold/combo.

**Expected test rows (preflight):** NBA PRA 6,252 + 5,705 = **11,957 triples / 872 games**; NBA non-PRA (PRT 5,832+5,497; PAT 5,737+5,208; RAT 5,712+5,187) = **33,173 triples / 872 games**; NFL REC = 611 + 649 = **1,260 triples / 386 games**.

## Models (identical marginals; baseline vs challenger)

- **Baseline (independence):** 8-cell product of the three closing no-vig main-line probabilities: `P_cell(y) = Π_i p_i^{y_i} (1−p_i)^{1−y_i}`.
- **Challenger (trivariate Gaussian copula):** latent `Z ~ N(0, R)` with unit diagonal and off-diagonals `ρ12, ρ13, ρ23`; thresholds `t_i = −Φ⁻¹(p_i)` (so `P(Z_i > t_i) = 1 − Φ(t_i) = p_i`). The 8 over/under cell probabilities are computed exactly from inclusion–exclusion using the three bivariate normal CDFs `B_ij = Φ₂(t_i, t_j; ρ_ij)` and the trivariate normal CDF `T = Φ₃(t_1, t_2, t_3; R)`:
  - `q_ij = P(over_i, over_j) = p_i + p_j − 1 + B_ij`
  - `P111 = p_1 + p_2 + p_3 − 2 + (B_12 + B_13 + B_23) − T`
  - `P110 = q_12 − P111`, `P101 = q_13 − P111`, `P011 = q_23 − P111`
  - `P100 = p_1 − P110 − P101 − P111`, etc.; `P000 = 1 − Σ other 7`.
  - Cell probabilities are clipped at 0 and renormalized to sum 1 (numerical guard only; report how many rows clipped).
  - Bivariate normal CDF: 24-node Gauss–Legendre on the Plackett integral (max abs error vs `scipy.stats.multivariate_normal.cdf` asserted < 1e-6 in preflight). Trivariate normal CDF: conditioning on variable 3, `∫_0^{Φ(t_3)} Φ₂((t_1−ρ13 z)/√(1−ρ13²), (t_2−ρ23 z)/√(1−ρ23²); ρ12|3) du` with `z = Φ⁻¹(u)`, evaluated by 192-point Gauss–Legendre on `u` and 96-point Gauss–Legendre inside each bivariate CDF; preflight max abs error vs high-accuracy `scipy.stats.multivariate_normal.cdf` asserted < 1e-5 on random points and correlation matrices.
- **Dependence fit (training-only, zero test-outcome use):** for each combo × fold, fit each pairwise `ρ_ij ∈ [−0.95, 0.95]` by bivariate MLE on the **training** triples' 2×2 pair cells `(y_i, y_j)` with the same training marginals `(p_i, p_j)` (identical objective to round 541's `fit_rho`, scalar bounded optimizer). Assemble `R`. If `R` is not positive definite, project to the nearest correlation matrix (eigen-clip eigenvalues to ≥ `1e-4`, reconstruct, rescale diagonal to 1) and report whether this triggered and the raw minimum eigenvalue; no test outcome enters any `ρ`.
- **Sensitivity (descriptive, unregistered):** an independent `ρ = 0` (identical to baseline) check; a training-only **joint 3-way MLE** of `(ρ12, ρ13, ρ23)` maximizing the 8-cell joint log-likelihood, compared out-of-sample to the pairwise-composite fit; and reporting fitted `ρ` matrices per fold (stability check).

## Scoring (proper joint scoring rule on the 8-cell distribution)

For each scored test triple, with predicted cell vector `P = (P_0..P_7)` and realized cell one-hot `Y`:
- **Joint Brier** `= Σ_{c=0..7} (P_c − Y_c)^2` (sum over the 8 cells; common factor cancels in the difference).
- **Joint log-loss** `= −log(clip(P_{realized cell}, 1e-6, 1−1e-6))`.
- **Per-row difference** `Δ = score(challenger trivariate copula) − score(independence)`; **negative = copula better than independence**.

## Registered looks (3; one shared sample id; Holm step-down; 2,000-draw game-cluster bootstrap, seed 20261246)

All 3 looks are joint **Brier** differences (trivariate copula − independence), pooled over folds within each listed sample, each triple row weighted equally:

1. `nba_pra_trivar_joint_brier_copula_minus_indep` — NBA points/rebounds/assists triples, folds 1–2 (preflight n = 11,957 triples / 872 games).
2. `nfl_rec_trivar_joint_brier_copula_minus_indep` — NFL receptions/reception_yds/rush_yds triples, folds 1–2 (preflight n = 1,260 triples / 386 games).
3. `nba_nonpra_trivar_joint_brier_copula_minus_indep` — NBA non-PRA 3-market combos (PRT, PAT, RAT) pooled, folds 1–2 (preflight n = 33,173 triples / 872 games).

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the ratio mean Δ (cluster sums / cluster counts), seed 20261246, 95% percentile CI; raw two-sided normal-approx p from bootstrap SD; Holm adjustment across the 3 looks. For look 3, cluster by `gid` (a game's rows across combos are one cluster). Where the bootstrap CI is degenerate, report the exact/analytic caveat rather than treating a degenerate bootstrap p as significance.

**Descriptive only (NOT registered looks):**
- Split by fold within each sample (fold 1 / fold 2 ΔBrier with game-cluster bootstrap).
- Per NBA combo (PRA, PRT, PAT, RAT) and per NFL fold.
- Joint log-loss Δ per sample and all-sport pooled; all-three-over event Brier Δ; at-least-two-over event Brier Δ.
- Realized 8-cell frequencies vs independence / copula implied cell means.
- Training-empirical constant cell-frequency baseline.
- Game-equal sensitivity: per-game mean Δ, then average over games (each game weighted equally) with game bootstrap.
- Fitted ρ matrices (ρ12, ρ13, ρ23) across folds and raw min eigenvalue / PD-projection count; agreement with round 541's pairwise ρ (descriptive).
- Full-joint-MLE sensitivity as above.
- Per-leg marginal calibration (realized over rates vs mean marginals) to show both models leave marginal miscalibration unfixed.

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- The trivariate copula would be a **paper-only shape result** only if a registered look has ΔBrier CI strictly below 0 AND Holm p ≤ 0.05 (copula better than independence), with the same sign in every fold of that sample and in the descriptive log-loss Δ.
- Any CI crossing 0 is reported as no demonstrated difference; CI above 0 as significantly worse.
- **Interpretation guard:** the independence baseline is the product of three marginal bookmaker no-vig probabilities, **not** a real joint same-game-parlay (SGP), bookmaker joint, or Kalshi combo quote. A copula win over independence would only show that bookmaker marginals for three markets on the same player are not jointly coherent under independence; it does not establish an edge over any joint market price, any real Kalshi ask, or any executable bet.

## Counts expected and files

All scored rows are **exposed historical bookmaker-close proxy triple-rows**: **0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions.** Files: `PREREG.md`, `score_round546.py`, `result.json`, `verify_round546.py`, `verification.json`, `REPORT.md`.
