# Round 541 — Pre-registration (written before any joint-score or dependence metric)

**Date:** 2026-12-26 PT (~1:45 PM PT)
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). CURRENT 9 and CURRENT 10 are OPEN / WAITING with no new scoreable data; P1–P5 and P6 are BLOCKED or DONE (P1 locked BLOCKED and not picked); the Nov 29 holdout has 0 qualifying held-out OOS and round 450 CBB stays sealed; no newly settled post-Dec-24 real-ask slice exists on disk (settled real-Kalshi files end 26DEC25; Dec 26 has not tipped/settled). The primary Dec 16 standing order is **full-season multi-season walk-forward** testing; the 2026-12-26 HARD RULE names **discrete count/copula decompositions** as option (1). This round runs the first **same-player cross-market bivariate Gaussian copula decomposition** on the multi-season NBA, NHL and NFL closing-line panels. New sample id **`cross_market_copula_joint_fs_wf_2023_2026`** (3 planned looks; capacity checked before outcomes: existing 0 / planned 3 / remaining 3).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–540).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 shadow validation and fresh real-Kalshi slice scoring are NOT scoreable this round:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25`; `research/strategy_lab/chalk_capture/data/settled.jsonl` max date code is 26DEC25 (32 `26DEC24` + 1,353 `26DEC25` tickers); `quote_time_log` Dec 26 snapshots are pregame only. Dec 24 was scored by round 540; Dec 25 by rounds 532/534/539; rescoring either violates HARD RULE 2026-12-22 (>20% overlap / zero new settled dates).
- `research/model_continuous/round_541/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Novelty and prior-look disclosure

- New sample id `cross_market_copula_joint_fs_wf_2023_2026`; `LOOK_LEDGER.jsonl` has **no existing look** on it.
- Rounds 536/537/538 ran **univariate** Negative Binomial count decompositions for single-market alt-line rungs (NBA, NFL, NHL). Round 541 is the **bivariate cross-market copula** version: same player, same game, two different prop markets, joint 2×2 over/under outcome cells. No prior `model_continuous` round has estimated a same-player cross-market copula on these panels.
- Related but different prior work: round 25 (exposed Nov 23–27 real-Kalshi same-player opposite-direction recorded-model-p factor on 4 dates); FBQ-048 date-latent copula pseudo-tickets in `engine/shadow_fixes.py` (shadow-fix validation, Dec 2026 legs); `research/freebuff_runs/fbq740/741` SGP correlation freebuff runs (other loop, different inputs).
- **No real Kalshi ask is involved.** The comparator (independence baseline) is the product of the two closing bookmaker no-vig main-line probabilities from the same panel. Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS. Historical seasons are already settled and exposed.
- Pre-registration was written after inspecting only schema, row/column counts, per-market marginal sums, and same-player pair counts. No cell-frequency table, dependence estimate (ρ), Brier, log-loss, or effect-direction metric was computed before this file.

## Data (read-only; no writes outside this round folder and the look ledger)

1. **NBA** `research/freebuff_runs/fs_nba_base.parquet` — 73,943 rows, 1,297 games, seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); one row per `(gid, pid, market)` at the main half-integer line `line`; `actual` realized count; `nv_over` closing bookmaker no-vig over probability (0 nulls; range 0.0507–0.7099); `over = 1(actual > line)` matches.
   - Pairs (same `gid`, same `pid`, main line): `PTS×REB` (points vs rebounds), `PTS×AST` (points vs assists), `REB×AST` (rebounds vs assists). Observed complete-pair counts in preflight: 19,041 / 18,155 / 18,097.
2. **NHL** `research/freebuff_runs/fs_nhl_contracts_features.parquet` — 14,298 rows, 389 games, seasons 2023-24 (4,023), 2024-25 (3,035), 2025-26 (3,093), 2026-27 (4,147); use `modal == True` main-line rows only (12,866 rows; one per `(gid, pid, market)`); `market_p` main-line closing probability; `line`; `actual`; `y = 1(actual > line)` (verified 100% match on modal rows).
   - Pair: `PTS×SOG` (`player_points` vs `player_shots_on_goal`), 5,649 complete player-game pairs by `(gid, pid)`.
3. **NFL** `research/freebuff_runs/fs_nfl_contracts_features.parquet` — 41,038 rows, 561 games, seasons 2023 (12,629), 2024 (13,825), 2025 (14,584); use `modal == True` main-line rows only (16,396 rows; one per `(gid, pid, market)`); `market_p` main-line closing probability; `line`/`modal_line`; `actual`; `y = 1(actual > line)` (verified 100% match on modal rows).
   - Primary pair: `REC×RECYDS` (`player_receptions` vs `player_reception_yds`), 6,389 complete player-game pairs by `(gid, pid)`.
   - Descriptive only (not registered looks): the other same-player NFL pairs `REC×RUSHYDS` (1,755) and `RECYDS×RUSHYDS` (1,857).

**Pair construction:** inner join the two market rows on `(gid, pid)`; keep pairs with finite `line`, `actual`, probability in (0,1). For each pair row, `y_A = 1(actual_A > line_A)`, `y_B = 1(actual_B > line_B)` (all main lines are half-integers); `y_cell` is the realized 2×2 cell in order `(A over, B over), (A over, B under), (A under, B over), (A under, B under)`.

## Folds (strictly chronological, game-disjoint; same folds as rounds 536/537/538)

- **NBA:** Fold 1 train 2023-24 → test 2024-25; Fold 2 train 2023-24 + 2024-25 → test 2025-26.
- **NHL:** Fold 1 train 2023-24 → test 2024-25; Fold 2 train 2023-24 + 2024-25 → test 2025-26; Fold 3 train 2023-24 + 2024-25 + 2025-26 → test 2026-27.
- **NFL:** Fold 1 train 2023 → test 2024; Fold 2 train 2023 + 2024 → test 2025.
- Assert train/test `gid` sets are disjoint in every fold.

## Models (challenger vs baseline), per pair × fold

Marginal probabilities are the closing bookmaker no-vig values `p_A, p_B` (the panel's own market probabilities); both models are anchored at these exact marginals.

**Baseline — independence product of closing marginals:**
`P11 = p_A p_B`, `P10 = p_A (1−p_B)`, `P01 = (1−p_A) p_B`, `P00 = (1−p_A)(1−p_B)`.

**Challenger — bivariate Gaussian copula (bivariate-probit) anchored at the same marginals:**
with `z_A = Φ⁻¹(p_A)`, `z_B = Φ⁻¹(p_B)`,
`P11 = Φ₂(z_A, z_B; ρ)`, `P10 = p_A − P11`, `P01 = p_B − P11`, `P00 = 1 − p_A − p_B + P11`,
where `Φ₂` is computed by Gauss–Legendre quadrature of the standard bivariate normal CDF (cross-checked against `scipy.stats.multivariate_normal.cdf` to ≤1e-7 max abs error in preflight).

**Dependence fit (training-only, zero test-outcome use):** for each pair × fold, maximize the 2×2 joint log-likelihood on the **training** player-game pairs only:
`ℓ(ρ) = Σ_train [ y_A y_B log P11 + y_A(1−y_B) log P10 + (1−y_A) y_B log P01 + (1−y_A)(1−y_B) log P00 ]`
over `ρ ∈ [−0.95, 0.95]` (scalar bounded optimizer). No test outcome enters `ρ`.

## Scoring (proper joint scoring rule on the 4-cell distribution)

For each scored test player-game pair, with predicted cell vector `P = (P11, P10, P01, P00)` and realized cell one-hot `Y`:
- **Joint Brier** `= Σ_{c=1..4} (P_c − Y_c)^2` (sum over the 4 cells; equals 2× average per-cell Brier; common factor cancels in the difference).
- **Joint log-loss** `= −log(clip(P_{realized cell}, 1e-6, 1−1e-6))`.
- **Per-row difference** `Δ = score(challenger copula) − score(independence)`; **negative = copula better than independence**.
- Also descriptive: both-over event Brier (`P11` vs `y_A y_B`) and marginals means; no extra registered look.

## Registered looks (3; Holm step-down; 2,000-draw game-cluster bootstrap, seed 20261241)

All looks are joint **Brier** differences (copula − independence), pooled over folds within each sport (each test player-game pair weighted equally; each sport is a separate sample id look family under one shared sample id, Holm across the 3):

1. `nba_pairs_joint_brier_copula_minus_indep` — NBA all 3 pairs (`PTS×REB`, `PTS×AST`, `REB×AST`), folds 1–2.
2. `nhl_points_sog_joint_brier_copula_minus_indep` — NHL `PTS×SOG`, folds 1–3.
3. `nfl_rec_recyds_joint_brier_copula_minus_indep` — NFL `REC×RECYDS`, folds 1–2.

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the ratio mean Δ (cluster sums / cluster counts), seed 20261241, 95% percentile CI; raw two-sided normal-approx p from bootstrap SD; Holm adjustment across the 3 looks. Cluster by `(sport, gid)` where sports are pooled.

**Descriptive (not registered looks):** joint log-loss Δ per sport and all-sports pooled; both-over Brier Δ; per-pair × fold Brier Δ and fitted ρ; lag-1 fold stability of ρ; test cell frequencies vs independence-implied cell means; Spearman rank correlation of raw `actual` counts on training rows; other NFL pairs; all-sports pooled joint Brier/LL.

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- The copula would be a **paper-only shape result** only if a registered look has ΔBrier CI strictly below 0 AND Holm p ≤ 0.05 (copula better than independence), with the same sign in every fold of that sport and in the descriptive log-loss Δ.
- Any CI crossing 0 is reported as no demonstrated difference; CI above 0 as significantly worse.
- **Interpretation guard:** the independence baseline is the product of two marginal bookmaker no-vig probabilities, **not** a real joint same-game-parlay (SGP) or Kalshi combo quote. A copula win over independence would only show that bookmaker marginals are not jointly coherent under independence; it does not establish an edge over any joint market price, any real Kalshi ask, or any executable bet.

## Counts expected

Expected scored test player-game pairs: NBA ~36k–38k, NHL ~4k, NFL ~4k (exact counts computed in the script). All are **exposed historical bookmaker-close proxy rows**: **0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions.** Files: `PREREG.md`, `score_round541.py`, `result.json`, `verify_round541.py`, `verification.json`, `REPORT.md`.
