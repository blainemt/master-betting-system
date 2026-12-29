# Round 542 — Pre-registration (written before any joint-score or dependence metric)

**Date:** 2026-12-26 PT (~2:50 PM PT)
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). CURRENT 9 and CURRENT 10 are OPEN / WAITING with no new scoreable data; P1–P6 are BLOCKED or DONE (P1 locked BLOCKED and not picked); the Nov 29 holdout has 0 qualifying held-out OOS and round 450 CBB stays sealed; no newly settled post-Dec-24 real-ask slice exists on disk (settled real-Kalshi files end 26DEC25; Dec 26 games are not settled: `quote_time_log` snapshots through 2026-12-26T22:00Z are pregame, `data/lists/*_2026-12-26.md` shows first tips 3:00 PM PT NBA / 5:00 PM PT NFL). The primary Dec 16 standing order is **full-season multi-season walk-forward** testing; the 2026-12-26 HARD RULE names **discrete count/copula decompositions** as option (1). This round runs the first **same-game cross-player (different players) bivariate Gaussian copula decomposition** on the multi-season NBA, NHL and NFL closing-line panels. New sample id **`same_game_cross_player_copula_fs_wf_2023_2026`** (3 planned looks; capacity checked before outcomes: existing 0 / planned 3 / remaining 3).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–541).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 shadow validation and fresh real-Kalshi slice scoring are NOT scoreable this round:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25` (741 `26DEC25` rows, **0** `26DEC26` tickers); `research/strategy_lab/chalk_capture/data/settled.jsonl` max date code is 26DEC25 (32 `26DEC24` + 1,353 `26DEC25`; **0** `26DEC26`); `quote_time_log` Dec 26 snapshots are pregame only. Dec 24 was scored by round 540; Dec 25 by rounds 532/534/539; rescoring either violates HARD RULE 2026-12-22 (>20% overlap / zero new settled dates).
- `research/model_continuous/round_542/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Novelty and prior-look disclosure

- New sample id `same_game_cross_player_copula_fs_wf_2023_2026`; `LOOK_LEDGER.jsonl` has **no existing look** on it (checked: 0 rows).
- Round 541 ran the same bivariate Gaussian copula method on **same-player cross-market** pairs (two different markets of the *same* player: NBA PTS×REB / PTS×AST / REB×AST, NHL PTS×SOG, NFL REC×RECYDS). That sample id `cross_market_copula_joint_fs_wf_2023_2026` is closed (3 of 3 looks used). **Round 542 is a different pair family: two different players in the same game, same market** (teammates or opponents). It answers a different question relevant to multi-leg same-game parlays: are two same-game players' prop outcomes jointly coherent under the product of their closing marginals?
- Rounds 536/537/538 ran univariate Negative Binomial alt-line decompositions; round 533/535/531 ran GBDT residual challengers. None used cross-player same-game pairs.
- **No real Kalshi ask is involved.** The comparator (independence baseline) is the product of the two closing bookmaker main-line probabilities from the same panel. Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS. Historical seasons are already settled and exposed.
- Pre-registration was written after inspecting only schema, row/column counts, per-market row counts, team labels, and cross-player pair counts. No cell-frequency table, dependence estimate (ρ), Brier, log-loss, or effect-direction metric was computed before this file. Outcome-free validity checks run in preflight: `(actual > line) == over/y` matches 100% on NBA/NHL/NFL modal rows; `(gid, pid, market)` is unique on all three panels; NHL team labels join 0 nulls from `fs_nhl_dataset.parquet` (2 teams per game on all 389 games).

## Data (read-only; no writes outside this round folder and the look ledger)

1. **NBA** `research/freebuff_runs/fs_nba_base.parquet` — 73,943 rows, 1,297 games, seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); one row per `(gid, pid, market)` at the main half-integer line `line`; `actual` realized count; `nv_over` closing bookmaker no-vig over probability; `over = 1(actual > line)`; `team` (0 nulls).
   - Same-game cross-player same-market pairs: within each `(gid, market)`, **all unordered pairs** of distinct players (`m` players → `C(m,2)` pairs). Total: **503,468** pairs = 236,417 same-team + 267,051 opponent, across 1,297 games and 4 markets (`player_assists`, `player_points`, `player_rebounds`, `player_threes`).
2. **NHL** `research/freebuff_runs/fs_nhl_contracts_features.parquet` — 14,298 rows, 389 games, seasons 2023-24..2026-27; use `modal == True` main-line rows only (12,866 rows; one per `(gid, pid, market)`); `market_p` main-line closing probability; `line`; `actual`; `y = 1(actual > line)`. Team label joined from `research/freebuff_runs/fs_nhl_dataset.parquet` on `(gid, pid)` (unique; 0 nulls; 2 teams per game).
   - Pair totals: **105,136** pairs = 50,259 same-team + 54,877 opponent, across 389 games and 2 markets (`player_points`, `player_shots_on_goal`); per-game-market players 10–36 (mean 16.5).
3. **NFL** `research/freebuff_runs/fs_nfl_contracts_features.parquet` — 41,038 rows, 561 games, seasons 2023–2025; use `modal == True` main-line rows only (16,396 rows; one per `(gid, pid, market)`); `market_p`; `line`; `actual`; `y = 1(actual > line)`. Team label = `home_team` if `home_flag == 1` else `away_team`.
   - Pair totals: **81,260** pairs = 37,262 same-team + 43,998 opponent, across 561 games and 3 markets (`player_reception_yds`, `player_receptions`, `player_rush_yds`).
- **All three sports combined: 689,864 cross-player pairs** (no pair is a same-player pair; `pid_i != pid_j`).

**Pair construction:** within each `(sport, gid, market)` take the panel rows ordered by player; build every unordered pair `(i, j)` with `i < j`. For each pair row, `y_A = 1(actual_A > line_A)`, `y_B = 1(actual_B > line_B)` (all main lines are half-integers); `y_cell` is the realized 2×2 cell in order `(A over, B over), (A over, B under), (A under, B over), (A under, B under)`. `relationship = same_team` if `team_i == team_j` else `opponent`.

## Folds (strictly chronological, game-disjoint; same folds as rounds 536/537/538/541)

- **NBA:** Fold 1 train 2023-24 → test 2024-25; Fold 2 train 2023-24 + 2024-25 → test 2025-26.
- **NHL:** Fold 1 train 2023-24 → test 2024-25; Fold 2 train 2023-24 + 2024-25 → test 2025-26; Fold 3 train 2023-24 + 2024-25 + 2025-26 → test 2026-27.
- **NFL:** Fold 1 train 2023 → test 2024; Fold 2 train 2023 + 2024 → test 2025.
- Assert train/test `gid` sets are disjoint in every fold.

**Expected scored test pair rows** (from metadata preflight, exact counts computed in the script):
- **NBA** 332,253 pairs / 874 games (same-team 155,980; opponent 176,273).
- **NHL** 81,887 pairs / 284 games (same-team 39,198; opponent 42,689).
- **NFL** 58,569 pairs / 388 games (same-team 26,896; opponent 31,673).
- All sports: 472,709 test pair rows / 1,546 sport-games.

## Models (challenger vs baseline), per group = sport × fold × relationship × market

Marginal probabilities are the closing bookmaker no-vig main-line values `p_A, p_B` of the two players; both models are anchored at these exact marginals.

**Baseline — independence product of closing marginals:**
`P11 = p_A p_B`, `P10 = p_A (1−p_B)`, `P01 = (1−p_A) p_B`, `P00 = (1−p_A)(1−p_B)`.

**Challenger — bivariate Gaussian copula (bivariate-probit) anchored at the same marginals:**
with `z_A = Φ⁻¹(p_A)`, `z_B = Φ⁻¹(p_B)`,
`P11 = Φ₂(z_A, z_B; ρ)`, `P10 = p_A − P11`, `P01 = p_B − P11`, `P00 = 1 − p_A − p_B + P11`,
where `Φ₂` is computed by 24-point Gauss–Legendre quadrature of the Plackett integral (same routine as round 541, cross-checked against `scipy.stats.multivariate_normal.cdf` to ≤1e-6 max abs error in preflight).

**Dependence fit (training-only, zero test-outcome use):** for each group (sport × fold × relationship × market), maximize the 2×2 composite (pairwise) joint log-likelihood on the **training** pairs only:
`ℓ(ρ) = Σ_train [ y_A y_B log P11 + y_A(1−y_B) log P10 + (1−y_A) y_B log P01 + (1−y_A)(1−y_B) log P00 ]`
over `ρ ∈ [−0.95, 0.95]` (scalar bounded optimizer). No test outcome enters `ρ`. Because pairs inside one game share players, the likelihood is a composite/pairwise likelihood; the point estimate is a pseudo-MLE and inference uses game-cluster bootstrap (below).

## Scoring (proper joint scoring rule on the 4-cell distribution)

For each scored test pair, with predicted cell vector `P = (P11, P10, P01, P00)` and realized cell one-hot `Y`:
- **Joint Brier** `= Σ_{c=1..4} (P_c − Y_c)^2` (sum over the 4 cells; common factor cancels in the difference).
- **Joint log-loss** `= −log(clip(P_{realized cell}, 1e-6, 1−1e-6))`.
- **Per-row difference** `Δ = score(challenger copula) − score(independence)`; **negative = copula better than independence**.

## Registered looks (3; one shared sample id; Holm step-down; 2,000-draw game-cluster bootstrap, seed 20265421)

All 3 looks are joint **Brier** differences (copula − independence), pooled over folds within each sport and pooled over both relationships and all markets (each test pair row weighted equally):

1. `nba_cross_player_joint_brier_copula_minus_indep` — NBA all same-game cross-player same-market pairs, folds 1–2 (expected n = 332,253 pairs / 874 games).
2. `nhl_cross_player_joint_brier_copula_minus_indep` — NHL all same-game cross-player same-market pairs, folds 1–3 (expected n = 81,887 pairs / 284 games).
3. `nfl_cross_player_joint_brier_copula_minus_indep` — NFL all same-game cross-player same-market pairs, folds 1–2 (expected n = 58,569 pairs / 388 games).

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the ratio mean Δ (cluster sums / cluster counts), seed 20265421, 95% percentile CI; raw two-sided normal-approx p from bootstrap SD; Holm adjustment across the 3 looks. Cluster by `(sport, gid)` where sports are pooled.

**Descriptive only (NOT registered looks):**
- Split by `relationship` (same-team vs opponent) within each sport, with the same game-cluster bootstrap.
- Per market × relationship × fold Brier Δ and fitted ρ.
- Joint log-loss Δ per sport and all-sports pooled; both-over event Brier Δ.
- Training-empirical constant cell-frequency baseline; realized cell frequencies vs copula / independence implied cell means.
- Game-equal sensitivity: per-game mean Δ, then average over games (each game weighted equally) with game bootstrap.
- Fitted ρ table across folds (stability check).

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- The copula would be a **paper-only shape result** only if a registered look has ΔBrier CI strictly below 0 AND Holm p ≤ 0.05 (copula better than independence), with the same sign in every fold of that sport and in the descriptive log-loss Δ.
- Any CI crossing 0 is reported as no demonstrated difference; CI above 0 as significantly worse.
- **Interpretation guard:** the independence baseline is the product of two marginal bookmaker no-vig probabilities, **not** a real same-game-parlay (SGP), bookmaker joint, or Kalshi combo quote. A copula win over independence would only show that bookmaker marginals for two same-game players are not jointly coherent under independence; it does not establish an edge over any joint market price, any real Kalshi ask, or any executable bet.

## Counts and files

All scored rows are **exposed historical bookmaker-close proxy pair-rows**: **0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions.** Files: `PREREG.md`, `score_round542.py`, `result.json`, `verify_round542.py`, `verification.json`, `REPORT.md`.
