# Round 536 — Pre-registration (written before scoring any outcome metric)

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) — **discrete count decomposition** on the multi-season NBA player-props panel (`research/freebuff_runs/fs_nba_base.parquet`, bookmaker-close no-vig proxy, 2023-24..2025-26). New sample id **`nba_count_decomp_altline_fs_wf_2023_2026`** (3 planned looks).

*Pre-scoring correction (before any outcome metric was computed): the look ledger permits at most 3 looks per sample id (`look_ledger.check_planned_looks`), so the NB-vs-prior comparison moved from a registered look to a descriptive contrast. The three registered looks are the NB-vs-proxy contrasts (pooled all-alt, YES-alt, NO-alt). No outcome was opened before this correction.*

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled, and rescoring Dec 19–25 for the shadow-fix rules is forbidden by the 2026-12-22 HARD RULE.
- **Fresh real-Kalshi slices checked for overlap before any scoring:**
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` Dec 18–25, 2026 PT has 10,775 newly settled tickers (incl. 4,310 NBA prop tickers Dec 18/21/22/23), but chalk_capture only records high-ask ("chalk", 0.88–0.99) rungs — it has no 40–60% main-line rung, so a main-line-anchored count distribution cannot be anchored there. Not used.
  - `research/model_continuous/quote_time_log` Dec 18–23, 2026 PT has 4,994 settled NBA prop tickers with full two-sided ladders, but **4,994/4,994 (100%) appear in `research/forward_tracker/log.jsonl`**, and rounds 510/521 already scored the forward-tracker Dec 19/21/22/23 prop legs; round 534 additionally scored 353 of those tickers. Re-scoring that slice would violate the 2026-12-22 HARD RULE (>20% overlap with prior scored legs). Aborted before scoring; not used.
- Under the 2026-12-26 PT HARD RULE, rounds 531/533/535 completed the non-linear GBDT residual tests on NFL/NBA/NHL props (all null); round 534 completed the microstructure quote-shock test; round 535's lead names a **fresh pre-registered discrete count/copula model** as the remaining multi-season option. This round is that test.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_536/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing to finish first.

## Novelty / prior-look disclosure

- New sample id `nba_count_decomp_altline_fs_wf_2023_2026`; `research/model_continuous/LOOK_LEDGER.jsonl` has **no existing look** on it (checked with `look_ledger.check_planned_looks` before opening outcomes).
- New question: this panel's **alt-line calibration** columns (`hit_yes_{1..6}`, `hit_no_{1..8}`, `p_implied_yes_k`, `p_implied_no_k`, `prior_hit_*`) have never been scored by any prior `model_continuous` round. Rounds 510/521/532/533 used this file only for the GH-008 gate fit or main-line GBDT residuals.
- **No real Kalshi ask is involved.** The comparator is the bookmaker closing no-vig main-line probability (`nv_over`) plus the panel's own Gaussian/Poisson alt-line proxy (`p_implied_*`, built from `nv_over` + the player's prior SD for points/rebounds/assists, or a Poisson-implied lambda for threes — see `fs_nba_build.py`). Every number is a **bookmaker-close proxy** result, not a Kalshi comparison and not held-out OOS.
- Exposed historical data: outcomes are already known and the panel was used by rounds 533/535-style work. Counts are reported as `exposed` historical rows; **0 real-Kalshi comparisons, 0 held-out OOS**.
- Pre-registration was written after inspecting only schema, row/column counts, missingness, alt-line validity/yield, and folds. No Brier, log-loss, calibration, or effect-direction metric for the challenger or baselines was computed before this file.

## Data (read-only)

`research/freebuff_runs/fs_nba_base.parquet` — 73,943 rows, 1,297 games, 3 seasons, 4 markets (`player_points` 19,347, `player_rebounds` 19,146, `player_assists` 18,195, `player_threes` 17,255); one row per `(gid, pid, market)` at the main half-integer line (`line` ∈ [0.5, 37.5], no integer lines); `actual` = realized count (0 missing, integer-valued); `nv_over` = closing bookmaker no-vig over probability (0 missing); `over = 1(actual > line)` matches on 73,943/73,943 rows.
Alt-line columns (from `fs_nba_build.py`): for side `yes`, cushions k=1..6, `alt_line_yes_k = line − k`, `hit_yes_k = 1(actual > alt_line_yes_k)`, `p_implied_yes_k` = 1 − Normal CDF((alt+0.5−μ)/sd_stat) (points/rebounds/assists) or Poisson sf (threes); for side `no`, cushions k=1..8, `alt_line_no_k = line + k`, `hit_no_k = 1(actual < alt_line_no_k)`, `p_implied_no_k`. `prior_hit_{side}_k` = share of the player's strictly-prior games satisfying the same alt-line condition. `hit_*` equals the corresponding comparison of `actual` and `alt_line_*` on 100% of non-missing rows (verified in preflight).

**Alt-line scoring table:** long format with one observation per `(row, side, k)` for side yes k=1..6 and side no k=1..8. Keep observations where `hit_{side}_{k}`, `p_implied_{side}_{k}` and `prior_hit_{side}_{k}` are all non-null (complete case; the comparison with `prior_hit` requires it). Report the number of dropped observations by side/cushion.

## Folds (strictly chronological, game-disjoint; same folds as round 533)

- **Fold 1:** train season 2023-24 (24,712 rows) → test season 2024-25 (25,256 rows).
- **Fold 2:** train seasons 2023-24 + 2024-25 (49,968 rows) → test season 2025-26 (23,975 rows).
- Assert: train/test `gid` sets disjoint; Fold-1 test `gid` set disjoint from Fold-2 test `gid` set. Test rows = 25,256 + 23,975 = 49,231 rows / 874 games. Model parameters are fitted on the fold's training seasons only and applied unchanged to that fold's test rows.

## Challenger — discrete Negative Binomial count decomposition

Per market m ∈ {player_points, player_rebounds, player_assists, player_threes} and per fold:
- **Family:** Negative Binomial count distribution on x ∈ {0,1,2,…} with mean μ > 0 and dispersion shape r_m > 0:
  `P(X = x) = Γ(x + r_m) / (Γ(r_m) x!) * (r_m/(r_m+μ))^r_m * (μ/(r_m+μ))^x`.
- **Main-line anchor:** for each row, solve μ(L, p; r_m) > 0 so that `P(X > L) = p` where L is the main half-integer line (so `P(X > L) = P(X ≥ ceil(L)) = 1 − F_NB(ceil(L) − 1)`) and p = recorded `nv_over`. Bisection on log μ ∈ [log 1e-4, log(max(40, 2L+200))], 80 iterations. Anchored probability at the main line equals `nv_over` to ≤1e-7 by construction (sanity check).
- **Fit r_m on training seasons only:** maximize the training log-likelihood of realized counts under the anchored distribution: `ℓ(r) = Σ_train log P_NB(actual_i ; μ_i(L_i, p_i; r), r)` via scalar bounded optimization over log r ∈ [log 0.25, log 500]. No test outcome enters r_m.
- **Alt-line predictions:** for every scored alt line, `P_yes = P(X > alt_line) = 1 − F_NB(floor(alt_line))`, `P_no = P(X < alt_line) = F_NB(floor(alt_line))` (alt lines are half-integers); clip to [1e-6, 1−1e-6] for log-loss only.

## Baselines

- **Proxy (existing panel shape):** `p_implied_{side}_{k}` — Gaussian-with-player-prior-SD for points/rebounds/assists; Poisson for threes. This is the panel's current alt-line shape transform of the same main-line market probability.
- **Prior (empirical prior history):** `prior_hit_{side}_{k}` — strictly-prior player empirical hit rate at the same cushion.

## Registered looks (3; Holm step-down; positive Δ = challenger worse)

All looks are scored on the pooled two test folds' alt-line long table (each alt-line observation weighted equally). `ΔBrier = mean[(p_chal − y)^2 − (p_base − y)^2]`.

1. `nb_vs_proxy_all_alt_dBrier` — all alt-line observations (YES k=1..6 + NO k=1..8), challenger NB vs proxy.
2. `nb_vs_proxy_yes_alt_dBrier` — YES alt-line observations only, NB vs proxy.
3. `nb_vs_proxy_no_alt_dBrier` — NO alt-line observations only, NB vs proxy.

**Inference:** 2,000-draw game-cluster (`gid`) bootstrap of the ratio mean ΔBrier (cluster sums / cluster counts), seed **20261236**, 95% percentile CI; raw two-sided p = `2 * norm.sf(|effect| / boot_sd)`; Holm adjustment across the 3 looks. Also report paired Δlog-loss with the same CI (descriptive, not a registered look).

**Descriptive (not a registered look):** all-alt-line ΔBrier of NB vs the empirical prior baseline (`prior_hit`), and proxy-vs-prior, with the same bootstrap CI and raw p (no Holm claim).

## Descriptive (not registered looks)

Per market × fold ΔBrier vs proxy; per cushion k; calibration bands by NB predicted probability ([0.50,0.70), [0.70,0.80), [0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,1.01)) with mean predicted vs realized hit for NB, proxy and prior; row-equal-weight sensitivity (average NB/proxy prediction across cushions within a `(gid,pid,market,side)` row then Brier); fitted r_m per market per fold; main-line anchor check.

## Decision rule

- No model, calibrator, blend, threshold or production file is promoted regardless of result. This is an exposed bookmaker-close proxy panel, not real Kalshi asks and not held-out OOS.
- The challenger would be a **paper-only shape result** only if a registered look has ΔBrier CI strictly below 0 AND Holm p ≤ 0.05 (NB better than the baseline), with the same sign in every market × fold and in the row-equal-weight sensitivity. A negative result (NB worse or CI crossing 0) closes this fixed specification on this panel.
- Any CI crossing 0 is reported as no demonstrated difference; CI above 0 as significantly worse.

## Counts expected

Expected alt-line observations: ~400k–800k (YES k=1..6 plus NO k=1..8 over 49,231 test rows; complete-case subset). All are **exposed historical bookmaker-close proxy rows**: **0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.** Files: `PREREG.md`, `score_round536.py`, `result.json`, `verify_round536.py`, `verification.json`.
