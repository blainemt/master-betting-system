# Round 543 — Pre-registration (written before any joint-score or dependence metric)

**Date:** 2026-12-26 PT (~3:45 PM PT)
**Work item:** Queue order / HARD RULE 2026-12-26 PT option (1). CURRENT 9 and CURRENT 10 are OPEN / WAITING with no new scoreable data; P1–P6 are BLOCKED or DONE (P1 locked BLOCKED and not picked); the Nov 29 holdout has 0 qualifying held-out OOS and round 450 CBB stays sealed; no newly settled post-Dec-24 real-ask slice exists on disk (settled real-Kalshi files end 26DEC25; Dec 26 games are in progress at 3:34 PM PT and not settled). The primary Dec 16 standing order is **full-season multi-season walk-forward** testing; the 2026-12-26 HARD RULE names **discrete count/copula decompositions** as option (1). This round runs the **same-game cross-player cross-market bivariate Gaussian copula decomposition** on the multi-season NBA, NHL and NFL closing-line panels — the last untested quadrant of the same-game 2×2 (same/different player × same/different market) after round 541 (same-player cross-market) and round 542 (cross-player same-market). New sample id **`cross_player_cross_market_copula_fs_wf_2023_2026`** (3 planned looks; capacity checked before outcomes: existing 0 / planned 3 / remaining 3).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–542).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 shadow validation and fresh real-Kalshi slice scoring are NOT scoreable this round:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25`; `research/strategy_lab/chalk_capture/data/settled.jsonl` max date code is 26DEC25 (32 `26DEC24` + 1,353 `26DEC25` tickers); at 3:34 PM PT on Dec 26 the Dec 26 games are not final. Dec 24 was scored by round 540; Dec 25 by rounds 532/534/539; rescoring either violates HARD RULE 2026-12-22 (>20% overlap / zero new settled dates).
- `research/model_continuous/round_543/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Novelty and prior-look disclosure

- New sample id `cross_player_cross_market_copula_fs_wf_2023_2026`; `LOOK_LEDGER.jsonl` has **no existing look** on it.
- Round 541 tested the **same-player cross-market** quadrant (same player, two different prop markets). Round 542 tested the **cross-player same-market** quadrant (two different players, same market). This round tests the remaining quadrant: **two different players, two different markets** in the same game. No prior `model_continuous` round has estimated a same-game cross-player cross-market copula on these panels.
- Rounds 536/537/538 ran univariate Negative Binomial count decompositions; rounds 531/533/535 ran GBDT residual challengers. This is a bivariate copula on paired closing marginals.
- **No real Kalshi ask is involved.** The comparator (independence baseline) is the product of the two closing bookmaker no-vig main-line probabilities from the same panel. Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS. Historical seasons are already settled and exposed.
- Pre-registration was written after inspecting only schema, row/column counts, per-market marginal sums, and cross-player cross-market pair counts. No cell-frequency table, dependence estimate (ρ), Brier, log-loss, or effect-direction metric was computed before this file.

## Data (read-only; no writes outside this round folder and the look ledger)

1. **NBA** `research/freebuff_runs/fs_nba_base.parquet` — 73,943 rows, 1,297 games, seasons 2023-24 (24,712), 2024-25 (25,256), 2025-26 (23,975); one row per `(gid, pid, market)` at the main half-integer line `line`; `actual` realized count; `nv_over` closing bookmaker no-vig over probability (0 nulls; range 0.0507–0.7099); `over = 1(actual > line)` matches; `team`.
2. **NHL** `research/freebuff_runs/fs_nhl_contracts_features.parquet` — 14,298 rows, 389 games, seasons 2023-24 (3,206 modal), 2024-25 (2,890), 2025-26 (2,924), 2026-27 (3,846); use `modal == True` main-line rows only (12,866 rows; one per `(gid, pid, market)`); `market_p` main-line closing probability; `line`; `actual`; `y = 1(actual > line)` matches on modal rows; `team` joined from `fs_nhl_dataset.parquet` on `(gid, pid)`.
3. **NFL** `research/freebuff_runs/fs_nfl_contracts_features.parquet` — 41,038 rows, 561 games, seasons 2023 (4,826 modal), 2024 (5,590), 2025 (5,980); use `modal == True` main-line rows only (16,396 rows; one per `(gid, pid, market)`); `market_p` main-line closing probability; `line`/`modal_line`; `actual`; `y = 1(actual > line)` matches on modal rows; `team = home_team if home_flag == 1 else away_team`.

**Pair construction (same as rounds 541/542 except market rule):** within each game, sort rows by `(market, pid)`; take all unordered row pairs `(i < j)`. Keep a pair only when **`pid_i != pid_j` AND `market_i != market_j`** (two different players and two different markets). Because rows are sorted by market, the first element has the alphabetically earlier market (`market_a < market_b`), fixing orientation: `p_a`/`y_a` belong to `market_a`. Keep pairs with finite `line`, `actual`, probability in (0, 1). For each pair row, `y_a = 1(actual_a > line_a)`, `y_b = 1(actual_b > line_b)` (all main lines are half-integers); `y_cell` is the realized 2×2 cell in order `(A over, B over), (A over, B under), (A under, B over), (A under, B under)`. `relationship` = same-team (`team_a == team_b`) or opponent.

**Pair counts (preflight, metadata only):**

| Sport | Total pairs | Test pairs | Test games | Market pairs |
|---|---:|---:|---:|---|
| NBA | 1,504,930 | 992,483 | 873 | assists×points 258,238; assists×rebounds 256,377; assists×threes 231,117; points×rebounds 271,584; points×threes 244,769; rebounds×threes 242,845 |
| NHL | 102,489 | 79,321 | 284 | points×SOG 102,489 (79,321 test) |
| NFL | 146,591 | 105,936 | 387 | rec_yds×receptions 73,025; rec_yds×rush_yds 37,772; receptions×rush_yds 35,794 |

## Folds (strictly chronological, game-disjoint; same folds as rounds 536–542)

- **NBA:** Fold 1 train 2023-24 → test 2024-25; Fold 2 train 2023-24 + 2024-25 → test 2025-26.
- **NHL:** Fold 1 train 2023-24 → test 2024-25; Fold 2 train 2023-24 + 2024-25 → test 2025-26; Fold 3 train 2023-24 + 2024-25 + 2025-26 → test 2026-27.
- **NFL:** Fold 1 train 2023 → test 2024; Fold 2 train 2023 + 2024 → test 2025.
- Assert train/test `gid` sets are disjoint in every fold/group.

## Models (same marginals; identical to rounds 541/542)

- **Baseline (independence):** `P_cell = product of the two closing bookmaker no-vig main-line probabilities`: `(p_a p_b, p_a(1−p_b), (1−p_a) p_b, (1−p_a)(1−p_b))`.
- **Challenger (bivariate Gaussian copula):** `P11 = Φ₂(Φ⁻¹(p_a), Φ⁻¹(p_b); ρ)`, `P10 = p_a − P11`, `P01 = p_b − P11`, `P00 = 1 − p_a − p_b + P11`, with `Φ₂` computed by 24-node Gauss–Legendre quadrature on the Plackett integral (max abs error vs scipy `multivariate_normal.cdf` asserted < 1e-6 in preflight).
- **Dependence fit (training-only, zero test-outcome use):** for each group (sport × fold × relationship × market_pair), maximize the 2×2 composite (pairwise) joint log-likelihood on the **training** pairs only:
`ℓ(ρ) = Σ_train [ y_a y_b log P11 + y_a(1−y_b) log P10 + (1−y_a) y_b log P01 + (1−y_a)(1−y_b) log P00 ]`
over `ρ ∈ [−0.95, 0.95]` (scalar bounded optimizer). No test outcome enters `ρ`. Because pair-rows inside one game share players, the likelihood is a composite/pairwise likelihood; the point estimate is a pseudo-MLE and inference uses game-cluster bootstrap (below).

## Scoring (proper joint scoring rule on the 4-cell distribution)

For each scored test pair, with predicted cell vector `P = (P11, P10, P01, P00)` and realized cell one-hot `Y`:
- **Joint Brier** `= Σ_{c=1..4} (P_c − Y_c)^2` (sum over the 4 cells; common factor cancels in the difference).
- **Joint log-loss** `= −log(clip(P_{realized cell}, 1e-6, 1−1e-6))`.
- **Per-row difference** `Δ = score(challenger copula) − score(independence)`; **negative = copula better than independence**.

## Registered looks (3; one shared sample id; Holm step-down; 2,000-draw game-cluster bootstrap, seed 20265431)

All 3 looks are joint **Brier** differences (copula − independence), pooled over folds within each sport and pooled over both relationships and all market pairs (each test pair row weighted equally):

1. `nba_cross_player_cross_market_joint_brier_copula_minus_indep` — NBA all same-game cross-player cross-market pairs, folds 1–2 (preflight n = 992,483 pairs / 873 games).
2. `nhl_cross_player_cross_market_joint_brier_copula_minus_indep` — NHL all same-game cross-player cross-market pairs, folds 1–3 (preflight n = 79,321 pairs / 284 games).
3. `nfl_cross_player_cross_market_joint_brier_copula_minus_indep` — NFL all same-game cross-player cross-market pairs, folds 1–2 (preflight n = 105,936 pairs / 387 games).

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the ratio mean Δ (cluster sums / cluster counts), seed 20265431, 95% percentile CI; raw two-sided normal-approx p from bootstrap SD; Holm adjustment across the 3 looks. Cluster by `(sport, gid)` where sports are pooled.

**Descriptive only (NOT registered looks):**
- Split by `relationship` (same-team vs opponent) within each sport, with the same game-cluster bootstrap.
- Per market_pair × relationship × fold Brier Δ and fitted ρ.
- Per market_pair × relationship (pooled folds).
- Joint log-loss Δ per sport and all-sports pooled; both-over event Brier Δ.
- Training-empirical constant cell-frequency baseline; realized cell frequencies vs copula / independence implied cell means.
- Game-equal sensitivity: per-game mean Δ, then average over games (each game weighted equally) with game bootstrap.
- Fitted ρ table across folds (stability check).

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- The copula would be a **paper-only shape result** only if a registered look has ΔBrier CI strictly below 0 AND Holm p ≤ 0.05 (copula better than independence), with the same sign in every fold of that sport and in the descriptive log-loss Δ.
- Any CI crossing 0 is reported as no demonstrated difference; CI above 0 as significantly worse.
- **Interpretation guard:** the independence baseline is the product of two marginal bookmaker no-vig probabilities, **not** a real joint same-game-parlay (SGP), bookmaker joint, or Kalshi combo quote. A copula win over independence would only show that bookmaker marginals for two different markets on two different players are not jointly coherent under independence; it does not establish an edge over any joint market price, any real Kalshi ask, or any executable bet.

## Counts expected and files

All scored rows are **exposed historical bookmaker-close proxy pair-rows**: **0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 promotions.** Files: `PREREG.md`, `score_round543.py`, `result.json`, `verify_round543.py`, `verification.json`, `REPORT.md`.
