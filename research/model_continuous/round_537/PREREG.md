# Round 537 — Pre-registration (written before scoring any outcome metric)

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) — **discrete count decomposition** on the multi-season NFL player-props panel (`research/freebuff_runs/fs_nfl_contracts_features.parquet`; bookmaker-close no-vig proxy, seasons 2023–2025). New sample id **`nfl_count_decomp_altline_fs_wf_2023_2025`** (3 planned looks).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`; checked before scoring).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled. Rescoring Dec 19–25 for the shadow-fix rules is forbidden by the 2026-12-22 HARD RULE.
- **Fresh real-Kalshi slices checked for overlap before any scoring:**
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` Dec 18–25, 2026 PT has newly settled tickers, but the `settled.jsonl` records only `ticker / result / settlement_value_dollars / status / fetch_ts`; the chalk snapshots store only high-ask ("chalk", 0.88–0.99) rungs with no main-line rung, so a main-line-anchored count distribution cannot be anchored there and the settled file has no ask column. Not used.
  - `research/model_continuous/quote_time_log` Dec 18–23, 2026 PT settled NBA prop tickers are **100% present in `research/forward_tracker/log.jsonl`**, and rounds 510/521 already scored the forward-tracker Dec 19/21/22/23 prop legs; round 534 additionally scored 353 of those tickers. Re-scoring that slice would violate the 2026-12-22 HARD RULE (>20% overlap with prior scored legs). Aborted before scoring; not used.
- Under the 2026-12-26 PT HARD RULE, rounds 531/533/535 completed non-linear GBDT residual tests on NFL/NBA/NHL props (all null); round 534 completed the microstructure quote-shock test; round 536 completed the NBA discrete Negative Binomial count decomposition (null). The named remaining multi-season option is a discrete count decomposition on the NFL player-props panel, whose **multi-threshold alt-line rungs** (explicit `modal` / `modal_line` / `alt_dir` columns) have never been scored by any `model_continuous` round. This round is that test.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_537/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing was left to finish.

## Novelty / prior-look disclosure

- New sample id `nfl_count_decomp_altline_fs_wf_2023_2025`; checked with `look_ledger.check_planned_looks` before opening outcomes — no existing look on it.
- New question: this panel's **alt-line rungs** (`modal == False`, `alt_dir` in {`high`, `low`, lower/higher lines around the `modal_line` main line) have never been scored as a count-decomposition target. Round 531 (`nfl_gbdt_nonlinear_residual_fs_wf_2023_2025_leakfix`) used the panel only for a main-line-anchored GBDT residual challenger vs the calibrated market logit (all looks significantly worse). Round 525 used it for the cross-market implied-YPR factor. Neither fitted a per-market Negative Binomial count shape anchored at the main line and scored it on the alt-line rungs against (a) a Poisson shape and (b) the bookmaker's own alt-line price.
- **No real Kalshi ask is involved.** The comparator is the bookmaker closing no-vig probability (`market_p`) at the main line (anchor) and at the alt line (market baseline). Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS.
- Exposed historical data: outcomes are already known and the panel was used by rounds 525/531. Counts are reported as `exposed` historical rows; **0 real-Kalshi comparisons, 0 held-out OOS**.
- Pre-registration was written after inspecting only schema, row/column counts, missingness, main/alt flags, fold sizes and alt-row counts. No Brier, log-loss, calibration, or effect-direction metric for the challenger or baselines was computed before this file.

## Data (read-only)

`research/freebuff_runs/fs_nfl_contracts_features.parquet` — 41,038 rows, 561 games, 3 seasons: 2023 (12,629 rows), 2024 (13,825), 2025 (14,584); markets `player_reception_yds` 21,145, `player_rush_yds` 10,105, `player_receptions` 9,788. One row per `(event_id, player, market, line)` at a half-integer `line`; `actual` = realized integer count (0 missing); `market_p` = closing bookmaker no-vig over probability at that line (0 missing); `y = 1(actual > line)` matches on 100% of rows (verified in preflight). `modal` flags the main line (exactly one `modal == True` row per `(event_id, player, market)`); `modal_line` is that main line on every row of the player-game; every alt row (`modal == False`) has `alt_dir` in {`high`, `low`} and a matching main-line row whose `market_p` is present (0 missing after merge).

**Alt-line scoring table:** all rows with `modal == False` in each fold's test season; each row carries its own alt `line`, `y`, alt `market_p` (market baseline) and the player-game's `modal_line` + main `market_p` (anchor). Expected test-fold alt rows = 16,839 (2024: 9,916 `reception_yds` / 1,505 `receptions` / 2,201 `rush_yds`; 2025: 5,387 / 610 / 2,607), 387 games.

## Folds (strictly chronological, game-disjoint)

- **Fold 1:** train season 2023 → test season 2024.
- **Fold 2:** train seasons 2023 + 2024 → test season 2025.
- Assert: train/test `gid` sets disjoint; Fold-1 test `gid` set disjoint from Fold-2 test `gid` set. Model parameters (`r_m`) are fitted on the fold's training seasons only and applied unchanged to that fold's test alt rows.

## Challenger — discrete Negative Binomial count decomposition

Per market m ∈ {`player_receptions`, `player_reception_yds`, `player_rush_yds`} and per fold:
- **Family:** Negative Binomial count distribution on x ∈ {0,1,2,…} with mean μ > 0 and dispersion shape r_m > 0:
  `P(X = x) = Γ(x + r_m) / (Γ(r_m) x!) * (r_m/(r_m+μ))^r_m * (μ/(r_m+μ))^x`.
- **Main-line anchor:** for each test alt row, solve μ(L, p; r_m) > 0 so that `P(X > L) = p` where L is that player-game's `modal_line` (so `P(X > L) = 1 − F_NB(floor(L))`) and p = the player-game's main-line `market_p`. Bisection on log μ ∈ [log 1e-4, log(max(40, 2L+300))], 80 iterations. Anchored probability at the main line equals `market_p` to ≤1e-7 by construction (sanity check).
- **Fit r_m on training seasons only:** maximize the training log-likelihood of realized `actual` counts on the training **main-line** rows (`modal == True`, one per player-game) under the anchored distribution: `ℓ(r) = Σ_train log P_NB(actual_i ; μ_i(L_i, p_i; r), r)` via scalar bounded optimization over log r ∈ [log 0.25, log 500]. No test outcome enters r_m.
- **Alt-line predictions:** for every scored alt row with alt line L_alt, `P_over = P(X > L_alt) = 1 − F_NB(floor(L_alt))`; clip to [1e-6, 1−1e-6] for log-loss only.

## Baselines

- **Poisson shape proxy (parametric, no overdispersion):** a Poisson distribution anchored at the same main line — solve λ so `P(X > modal_line) = main market_p` (bisection on log λ), then `P_over = 1 − F_Poisson(floor(L_alt), λ)`. Same anchor, one fewer free parameter (no fitted dispersion).
- **Market baseline:** the alt row's own closing bookmaker no-vig probability `market_p` at the alt line.

## Registered looks (3; Holm step-down; positive ΔBrier = challenger worse)

All looks scored on the pooled two test folds' alt-line table (each alt-line row weighted equally). `ΔBrier = mean[(p_chal − y)^2 − (p_base − y)^2]`.

1. `nb_vs_poisson_all_alt_dBrier` — all test alt rows, NB vs Poisson-shape proxy.
2. `nb_vs_market_all_alt_dBrier` — all test alt rows, NB vs closing bookmaker alt-line `market_p`.
3. `nb_vs_market_receptions_dBrier` — `player_receptions` alt rows only (the pure-count market), NB vs closing bookmaker alt-line `market_p`.

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the mean ΔBrier (cluster sums / cluster counts), seed **20261237**, 95% percentile CI; raw two-sided p = `2 * norm.sf(|effect| / boot_sd)`; Holm adjustment across the 3 looks. Also report paired Δlog-loss with the same CI (descriptive, not a registered look).

## Descriptive (not registered looks)

Per market × fold ΔBrier for NB vs Poisson and NB vs market; per `alt_dir` (`high` / `low`); per alt-line distance from main line; calibration bands by NB predicted probability with mean predicted vs realized hit for NB, Poisson, and market; row-equal-weight sensitivity; fitted `r_m` per market per fold; main-line anchor check; NB-vs-Poisson per market; market-vs-anchor sanity descriptive.

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- The challenger would be a **paper-only shape result** only if a registered look has ΔBrier CI strictly below 0 AND Holm p ≤ 0.05 (NB better than the baseline), with the same sign in every market × fold and in the row-equal-weight sensitivity. A negative result (NB worse or CI crossing 0) closes this fixed specification on this panel.
- Any CI crossing 0 is reported as no demonstrated difference; CI above 0 as significantly worse.

## Counts expected

Expected alt-line observations: 16,839 test-fold alt rows across 387 games (all are **exposed historical bookmaker-close proxy rows**): **0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.** Files: `PREREG.md`, `score_round537.py`, `result.json`, `verify_round537.py`, `verification.json`.
