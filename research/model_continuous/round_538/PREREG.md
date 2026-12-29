# Round 538 — Pre-registration (written before scoring any outcome metric)

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) — **discrete count decomposition** on the multi-season NHL player-props panel (`research/freebuff_runs/fs_nhl_contracts_features.parquet`; bookmaker-close no-vig proxy, seasons 2023-24..2026-27). New sample id **`nhl_count_decomp_altline_fs_wf_2023_2027`** (3 planned looks).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (checked 2026-12-26 PT before scoring; find returned no `*union*` / `*historical*ledger*` file).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` remains `status: blocked_no_eligible_join` (n=0); the last reliability refresh on disk is `reliability_2026-11-29/2026-12-18_REFRESH.md`.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT, 31,540 rows) has max ticker date code `26DEC25` and contains `0` tickers with date code `26DEC26`; round 532 already scored the single Dec 25 PT slice. No Dec 26 PT game has settled. Rescoring Dec 19–25 is forbidden by the 2026-12-22 HARD RULE.
- **Fresh real-Kalshi slices checked before scoring and aborted for overlap / anchor reasons (0 outcome metrics computed):**
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` Dec 18–25, 2026 PT records only `ticker / result / settlement_value_dollars / status / fetch_ts` (no ask column); chalk snapshots hold only high-ask rungs with no main-line rung, so a main-line-anchored count distribution cannot be anchored there. Not used.
  - `research/freebuff_runs/fs_parlay_forward_legs.parquet` (59,814 real `kalshi_ask` legs, Nov–Dec 1–16 2026 PT) sits inside the already-exposed Dec 2–17, 2026 window that rounds 510/512/521 and MR-60 scored; rescoring that slice would violate the 2026-12-22 HARD RULE. Not used.
  - `research/model_continuous/quote_time_log` Dec 18–23 settled NBA prop tickers already scored by rounds 510/521/534. Not used.
- Under the 2026-12-26 PT HARD RULE, rounds 531/533/535 completed GBDT residual tests on NFL/NBA/NHL props (all null); round 534 the microstructure quote-shock test; rounds 536/537 the NBA and NFL discrete Negative Binomial count decompositions on their alt-line rungs (both null vs the closing market price). The named remaining option is the same discrete count decomposition on the **NHL player-props panel alt-line rungs** (explicit `modal` flag; 1,432 alt rows total), which has never been scored by any `model_continuous` round. This round is that test.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_538/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing was left to finish.

## Novelty / prior-look disclosure

- New sample id `nhl_count_decomp_altline_fs_wf_2023_2027`; checked with `look_ledger.check_planned_looks` before opening outcomes — no existing look on it.
- New question: this panel's **alt-line rungs** (`modal == False`, a second line on 1,422 player-games and a third line on 5 player-games; above or below the player-game's unique `modal == True` main line) have never been scored as a count-decomposition target. Round 535 (`nhl_gbdt_nonlinear_residual_fs_wf_2023_2027`) used this panel only for a main-line-anchored GBDT residual challenger vs the calibrated market logit (all 3 looks significantly worse). Rounds 511–530 used the NHL panel only for main-line linear-logit residual factor tests. None fitted a per-market Negative Binomial count shape anchored at the main line and scored it on the alt-line rungs against (a) a Poisson shape and (b) the bookmaker's own alt-line price.
- **No real Kalshi ask is involved.** The comparator is the bookmaker closing no-vig probability (`market_p`) at the main line (anchor) and at the alt line (market baseline). Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS.
- Exposed historical data: outcomes are already known and the panel was used by rounds 511–530/535. Counts are reported as `exposed` historical rows; **0 real-Kalshi comparisons, 0 held-out OOS**.
- Pre-registration was written after inspecting only schema, row/column counts, missingness, main/alt flags, fold sizes, alt-row counts and ten raw head rows. No aggregate Brier, log-loss, calibration, or effect-direction metric for the challenger or baselines was computed before this file.

## Data (read-only)

> **Pre-scoring count correction (2026-12-26 PT):** the first draft of this file listed the alt-row split as 690 points / 742 SOG. That was an arithmetic typo in the panel description; the actual panel counts are 702 points / 730 SOG (total 1,432 alt rows). No test rule, fold, market, look or decision rule changed. The correction was made before any outcome metric was computed.

`research/freebuff_runs/fs_nhl_contracts_features.parquet` — 14,298 rows, 389 games (`event_id` = `gid` = 389 unique games), 4 seasons: 2023-24 (4,023 rows), 2024-25 (3,035), 2025-26 (3,093), 2026-27 (4,147); markets `player_points` 6,870 main + 702 alt rows, `player_shots_on_goal` 5,996 main + 730 alt rows. One `modal == True` row per `(event_id, pid, market)` group (12,866 groups, 0 duplicate main keys); 1,432 alt rows (`modal == False`), every alt row has a matching main-line row for the same `(event_id, pid, market)` (0 missing). `actual` = realized integer count (0 missing); `market_p` = closing bookmaker no-vig over probability at that line (0 missing); `y = 1(actual > line)` matches on 100% of rows (verified in preflight). All main lines are half-integers (0.5–5.5); all alt lines are half-integers too (0.5–4.5).

**Alt-line scoring table:** all rows with `modal == False` in each fold's test season; each row carries its own alt `line`, `y`, alt `market_p` (market baseline) and the player-game's main `line` + main `market_p` (anchor). Expected test-fold alt rows = 615: 2024-25: 145 (12 `player_points` / 133 `player_shots_on_goal`); 2025-26: 169 (29 / 140); 2026-27: 301 (63 / 238).

## Folds (strictly chronological, game-disjoint)

- **Fold 1:** train season 2023-24 → test season 2024-25.
- **Fold 2:** train seasons 2023-24 + 2024-25 → test season 2025-26.
- **Fold 3:** train seasons 2023-24 + 2024-25 + 2025-26 → test season 2026-27.
- Assert: train/test `gid` sets disjoint; Fold-1 test `gid` set disjoint from Fold-2 and Fold-3 test `gid` sets; Fold-2 test disjoint from Fold-3 test's training `gid`s is enforced by the train/test assertion. Model parameters (`r_m`) are fitted on the fold's training seasons only and applied unchanged to that fold's test alt rows.

## Challenger — discrete Negative Binomial count decomposition

Per market m ∈ {`player_points`, `player_shots_on_goal`} and per fold:
- **Family:** Negative Binomial count distribution on x ∈ {0,1,2,…} with mean μ > 0 and dispersion shape r_m > 0:
  `P(X = x) = Γ(x + r_m) / (Γ(r_m) x!) * (r_m/(r_m+μ))^r_m * (μ/(r_m+μ))^x`.
- **Main-line anchor:** for each test alt row, solve μ(L, p; r_m) > 0 so that `P(X > L) = p` where L is that player-game's main line (so `P(X > L) = 1 − F_NB(floor(L))`) and p = the player-game's main-line `market_p`. Bisection on log μ ∈ [log 1e-4, log(max(300, 2L+300))], 80 iterations. Anchored probability at the main line equals `market_p` to ≤1e-7 by construction (sanity check).
- **Fit r_m on training seasons only:** maximize the training log-likelihood of realized `actual` counts on the training **main-line** rows (`modal == True`, one per player-game) under the anchored distribution: `ℓ(r) = Σ_train log P_NB(actual_i ; μ_i(L_i, p_i; r), r)` via scalar bounded optimization over log r ∈ [log 0.25, log 500]. Non-finite `logpmf` values (if any) are clipped to a fixed finite floor `−700.0`, constant across r for the same rows. No test outcome enters r_m.
- **Alt-line predictions:** for every scored alt row with alt line L_alt, `P_over = P(X > L_alt) = 1 − F_NB(floor(L_alt))`; clip to [1e-6, 1−1e-6] for log-loss only.

## Baselines

- **Poisson shape proxy (parametric, no overdispersion):** a Poisson distribution anchored at the same main line — solve λ so `P(X > main_line) = main market_p` (bisection on log λ), then `P_over = 1 − F_Poisson(floor(L_alt), λ)`. Same anchor, one fewer free parameter (no fitted dispersion).
- **Market baseline:** the alt row's own closing bookmaker no-vig probability `market_p` at the alt line.

## Registered looks (3; Holm step-down; positive ΔBrier = challenger worse)

All looks scored on the pooled three test folds' alt-line table (each alt-line row weighted equally). `ΔBrier = mean[(p_chal − y)^2 − (p_base − y)^2]`.

1. `nb_vs_poisson_all_alt_dBrier` — all test alt rows, NB vs Poisson-shape proxy.
2. `nb_vs_market_all_alt_dBrier` — all test alt rows, NB vs closing bookmaker alt-line `market_p`.
3. `nb_vs_market_sog_dBrier` — `player_shots_on_goal` alt rows only (the pure-count market, larger alt slice), NB vs closing bookmaker alt-line `market_p`.

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the mean ΔBrier (cluster sums / cluster counts), seed **20261238**, 95% percentile CI; raw two-sided p = `2 * norm.sf(|effect| / boot_sd)`; Holm adjustment across the 3 looks. Also report paired Δlog-loss with the same CI (descriptive, not a registered look).

## Descriptive (not registered looks)

Per market × fold ΔBrier for NB vs Poisson and NB vs market; per alt direction relative to the main line (`above_main` = line above main line, `below_main` = line below main line); per alt-line distance from main line; calibration bands by NB predicted probability with mean predicted vs realized hit for NB, Poisson, and market; row-equal-weight sensitivity; fitted `r_m` per market per fold; main-line anchor check; NB-vs-Poisson per market; market-vs-anchor sanity descriptive.

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- The challenger would be a **paper-only shape result** only if a registered look has ΔBrier CI strictly below 0 AND Holm p ≤ 0.05 (NB better than the baseline), with the same sign in every market × fold and in the row-equal-weight sensitivity. A negative result (NB worse or CI crossing 0) closes this fixed specification on this panel.
- Any CI crossing 0 is reported as no demonstrated difference; CI above 0 as significantly worse.

## Counts expected

Expected alt-line observations: 615 test-fold alt rows across 3 folds (all are **exposed historical bookmaker-close proxy rows**): **0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.** Files: `PREREG.md`, `score_round538.py`, `result.json`, `verify_round538.py`, `verification.json`.
