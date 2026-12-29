# Round 528 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; the daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked. P2 is DONE for paper replay and BLOCKED for production enable.
- **Prospective post-Dec-18 real-ask shadow validation is NOT scoreable this round.** A read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 ~22:25 PT (file mtime 2026-12-25 10:12:54 PT) finds **30,802 rows / 30,802 unique tickers**; ticker dates after 2026-12-23 are **only the same 3 Dec 25 PT sides from one SAS@NYK game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`, all `result=yes`). The file has not updated since round 527. Round 521 already scored the Dec 23 PT slice; rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- Round 528 had no partial work (only PROMPT/freebuff files, exit_code 0, elapsed 1,383 s, no PREREG/REPORT/scripts).

## Factor (new construction; prior-timed player on-ice shot-attempt share)

**Player prior on-ice shot-attempt share (`oi_cf_share`, "Corsi share while on ice")** — strictly PRIOR within player groups from `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, 161,297 rows, 4,481 games, 2023-10-10..2026-12-15). The dataset already carries current-game on-ice shot attempts for and against (`on_cf`, `on_ca`; mean 12.87 each per skater-game, available for all 147,005 r2-sourced rows through 2026-10-20; NaN for box-only 2026-27 games after 2026-10-20).

- For each player, rows sorted by `start_dt` (tie-break `gid`). Only **strictly prior** games (`shift(1)` then rolling) enter the feature; the target game's own `on_cf`/`on_ca` never enter it.
- Window = the player's last **up to 20** prior games. Let `cf` = sum of `on_cf`, `ca` = sum of `on_ca` over that window.
- **Eligibility** (else NaN): at least **5** prior games in the window; **no missing** `on_cf` or `on_ca` among the prior games in the window (`n_valid == n_rows_in_window`); and `cf + ca >= 50` total prior on-ice shot attempts.
- Shrunk share: `oi_cf_share = (cf + 0.5 * 100) / (cf + ca + 100)` (shrink toward 0.500 with 100 pseudo shot attempts).
- Model variable: `oc1 = (oi_cf_share - 0.500) / 0.100` = the player's prior on-ice shot-attempt share, **per +10.0 pp above 50%**.

Panel preflight (feature-only, no outcome direction opened; read-only):
- Feature distribution on eligible box rows: n=**141,917**, mean **0.4990**, SD **0.0418**, min 0.331, p25 0.4708, median 0.4981, p75 0.5269, max 0.6621. Contract rows: mean **0.5118**, SD **0.0397**.
- **Contracts** usable rows (non-missing `y`, `market_p`, `oi_cf_share`): **13,969 rows / 382 games / 298 dates** — points **7,394** (2023-24 2,112; 2024-25 1,504; 2025-26 1,563; 2026-27 2,215; expected test **5,282 rows / 284 games**), SOG **6,575** (1,646; 1,520; 1,525; 1,884; expected test **4,929 rows / 284 games**).
- **Box** usable skater-game rows (non-missing `oi_cf_share`, `toi_prior`, rate prior, outcome): **141,917 rows / 4,146 games** — 2023-24 42,886 / 1,237; 2024-25 46,529 / 1,312; 2025-26 46,575 / 1,312; **2026-27 5,927 / 285** (early-season subset through ~Oct 20 because `on_cf`/`on_ca` is missing after 2026-10-20, plus small numbers of returning players whose last 20 games are earlier; feature existent through 2026-12-16). Expected test rows **99,031 / 2,909 games**. All 96 2026-27 contract games are in the on-`on_cf`-nonnull early-season set, so the 2026-27 contract fold is full.

Hypothesis: a player whose team out-attempts the opponent while he is on the ice (positive prior on-ice shot-attempt share) is in a favorable offensive role / strong line; the closing player-prop market may only partly reflect on-ice process, so such players should exceed their calibrated closing-market over-rate (points), and generate more points and shots on goal than their prior individual rate × TOI implies. This is the player-level analogue of the team-level process measure tested in round 517 (`shot_minus_goal`, null against the closing market).

Pre-registered direction:
- **Points over-probability (primary, contracts): positive** residual coefficient on `oc1` (per +10 pp prior on-ice shot share, players have higher actual over-rate than the calibrated closing-market baseline implies).
- **Box expected points: positive** `oc1` coefficient beyond `point_rate60_prior * toi_prior / 60`.
- **Box SOG: positive** as well (second directional look: better on-ice process → more shot volume). Positive ΔLL = challenger better, negative = worse.
- Contracts SOG is evaluated and reported as a **descriptive specificity check only** (not in the registered Holm family).

Novelty / prior-look disclosure:
- The rolling prior on-ice shot-attempt share construct `oi_cf_share` is **new**: `on_cf`/`on_ca` appear only as raw current-game columns in the dataset build (`fs_nhl_build.py`) and `on_cf`/`on_ca` are **absent** from `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS, production NHL models (`models/v2/nhl`, `models/v3`, `engine/`), and rounds 511–527 (`pdo10, pull_secs, pens_drawn, fo_pct, close_tot, ppg_for, shot_minus_goal, opp_ppg_against, en_gf, comeback, opp_pull_secs, opp_pdo10, opp_en_ga, finish_luck, travel7`) and round 525 (NFL `ypr1`).
- Prior exposure disclosed: queue Scout leads about "remaining-teammate points … absent shot share" (line ~946, different concept: absent-player concentration) and "goalie rebound tendency × skater rebound-shot share" (line ~957, different concept: rebound shots, in-play proxies) were never tested on this panel; `research/NEGATIVE_RESULTS.md` and `research/model_continuous/*.md` contain no on-ice Corsi-share test; `LOOK_LEDGER.jsonl` has 0 rows with `corsi`, `on_ice` or `oi_cf`.
- No sample exists in `research/model_continuous/LOOK_LEDGER.jsonl` under the new sample id below (`check_planned_looks` reports 0 existing, 3 planned, 3 remaining). New sample id below.

Strongest pre-registered counterargument: on-ice shot-attempt share is a shared team/line trait driven by teammates, deployment, score state and opponent strength — all of which closing player-prop markets already price. Prior individual rate and TOI already rank the player; the residual on-ice process is noisy over 20 games (SD of the shrunk share 0.042, only 0.42 SD per 10 pp) and the priced panel has only ~284 test games, so power is low. The 2026-27 box fold is early-season only. The panel uses vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. A null result is the expected outcome.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (14,298 rows; `player_points`, `player_shots_on_goal`; `y=1` iff over hit; `market_p` = bookmaker closing over probability; `modal` marks the main line).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (161,297 box skater-game rows, 4,481 games, seasons 2023-24..2026-27 through 2026-12-15; `y_goals`, `y_sog`, `y_points`, `toi_prior`, `point_rate60_prior`, `sog_rate60_prior`, `on_cf`, `on_ca`, `start_dt`).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27

## Models (fitted per fold on training seasons only)

- **Contracts points (primary look):** logistic `y ~ 1 + logit(market_p)` (baseline) vs challenger `+ oc1`, on all eligible `player_points` contract rows (modal and alt lines). Report the residual `oc1` coefficient (log-odds per +10 pp prior on-ice shot share) per fold.
- **Box points:** Poisson GLM with offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `oc1`.
- **Box SOG:** Poisson GLM with offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `oc1`.
- Contracts SOG uses the same logistic contrast, descriptive only.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_points_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline) on eligible points contract rows across the 3 test folds; negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline) on box points; positive = challenger better.
3. `box_sog_dLL_per_row` — same for box SOG; positive = challenger better.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261232); normal-approximation p from bootstrap SE; Holm across the 3 looks. Per-fold, contracts-SOG, and any fixed-threshold descriptives (low `oi_cf_share <= 0.48`, mid 0.48–0.52, high `>= 0.52`) are descriptive and not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score or panel signal; a market edge requires a negative contracts-points ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 (and a positive residual `oc1` coefficient in the pre-registered direction) and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
