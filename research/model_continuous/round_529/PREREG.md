# Round 529 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; the daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked. P2 is DONE for paper replay and BLOCKED for production enable.
- **Prospective post-Dec-18 real-ask shadow validation is NOT scoreable this round.** A read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 23:19 PT (file mtime 2026-12-25 10:12:54 PT) finds **30,437 unique settled tickers**, max settled ticker date **2026-12-25**; ticker dates after 2026-12-23 are **only the same 3 Dec 25 PT sides from one SAS@NYK game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`). The file has not updated since rounds 525–528. Round 521 already scored the Dec 23 PT slice (2,108 settled tickers on that date); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- Round 529 had no partial work (only PROMPT/freebuff files; no PREREG/REPORT/scripts).

## Factor (new construction; prior-timed player shot accuracy)

**Player prior on-net shot accuracy (`shot_acc_prior`)** — strictly PRIOR within player groups from `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, 161,297 rows, 4,481 games, 2023-10-10..2026-12-15). The dataset carries current-game individual **unblocked shot attempts** `iff` (individual Fenwick For, all unblocked shot attempts: shots on goal plus missed shots; non-null on the 147,002 r2-sourced rows/games 2023-10-10..2026-10-20; NaN on box-only 2026-27 rows after 2026-10-20) and current-game shots on goal `y_sog`.

- For each player, rows sorted by `start_dt` (tie-break `gid`). Only **strictly prior** games (`shift(1)` then rolling) enter the feature; the target game's own `iff`/`y_sog` never enter it.
- Window = the player's last **up to 20** prior games. Let `iff_s` = sum of `iff`, `sog_s` = sum of `y_sog`, `toi_s` = sum of `cur_toi` (minutes) over that window.
- **Eligibility** (else NaN): at least **5** prior games in the window; **no missing** `iff` among the prior games in the window (`n_valid == n_rows_in_window`); `toi_s >= 60.0` minutes; and `iff_s >= 50` unblocked shot attempts.
- Shrunk accuracy: `shot_acc_prior = (sog_s + 0.67 * 100) / (iff_s + 100)` (shrink toward the league on-net share 0.67 with 100 pseudo unblocked attempts).
- Model variable: `ac1 = (shot_acc_prior − 0.670) / 0.050` = the player's prior on-net accuracy, **per +5.0 pp above 67%**.

Panel preflight (feature-only, no outcome direction opened; read-only):
- Eligible box rows: **54,429 rows / 3,982 games** — 2023-24 15,580 / 1,165; 2024-25 18,389 / 1,312; 2025-26 18,266 / 1,312; 2026-27 2,194 / 193 (early-season subset because `iff` source coverage ends 2026-10-20). Expected test rows **38,849 / 2,817 games**.
- Feature distribution on eligible box rows: mean **0.6712**, SD **0.0263**, min 0.5640, p25 0.6536, median 0.6722, p75 0.6893, max 0.7753. Contract rows: mean **0.6706**, SD **0.0261**.
- **Contracts** usable rows (non-missing `y`, `market_p`, `shot_acc_prior`): **10,385 rows / 379 games / 295 dates** — `sog` **5,256** (2023-24 1,287; 2024-25 1,312; 2025-26 1,289; 2026-27 1,368; expected test **3,969 rows / 284 games**), `points` **5,129** (1,549; 1,185; 1,179; 1,216; expected test **3,580 rows / 284 games**). All contract seasons are fully covered because 2026-27 contract games are in the early-season r2 window.
- Feature correlations on eligible box rows: `shot_acc_prior` with `sog_rate60_prior` **0.335**, `point_rate60_prior` **0.130**, `toi_prior` **−0.006** (weakly collinear with the prior rates already used by the baseline offsets; a genuinely separate accuracy trait, not the SOG volume rate).

Hypothesis: `iff` is the player-level analogue of shot volume; `sog / iff` is the share of a player's unblocked attempts that hit the net (miss rate = 1 − accuracy). On-net accuracy is a partially noisy trait: conditional on the prior SOG rate (box baseline offset) or on the closing prop price (contracts baseline), players with unusually high prior accuracy should see **regression toward the league 0.67** in the next game's SOG — their actual SOG should fall short of what their prior SOG rate implies, and of what the closing SOG market implies if the market over-extrapolates accuracy. This is distinct from round 526's finishing luck (goals per SOG, i.e. shooting%, not shots on net per unblocked attempt) and from the model's `sog_rate60_prior` (volume).

Pre-registered direction:
- **Contracts SOG over-probability (primary, priced): negative** residual coefficient on `ac1` (per +5 pp prior accuracy, actual over-rate is LOWER than the calibrated closing-market baseline implies); challenger ΔBrier expected negative (better).
- **Box SOG: negative** `ac1` coefficient beyond the offset `log(sog_rate60_prior * toi_prior / 60)` (mean reversion toward 0.67); positive ΔLL = challenger better.
- **Box points: two-sided** (no directional prediction; points is a downstream outcome that depends on shooting% and assists, not directly on on-net accuracy). Positive ΔLL = challenger better.
- Contracts points is evaluated as a **descriptive specificity check only** (not in the registered Holm family).

Novelty / prior-look disclosure:
- The rolling prior on-net accuracy construct `shot_acc_prior` from `iff`/`y_sog` is **new**: `iff`/`icf`/`on_cf`/`on_ca` appear only as raw current-game columns in the dataset build (`fs_nhl_build.py`) and are **absent** from `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS, serving models (`models/v2/nhl`, `models/v3`, `engine/`), and rounds 511–528 (`pdo10, pull_secs, pens_drawn, fo_pct, close_tot, ppg_for, shot_minus_goal, opp_ppg_against, en_gf, comeback, opp_pull_secs, opp_pdo10, opp_en_ga, finish_luck, travel7, oi_cf_share`) and round 525 (NFL `ypr1`).
- Prior exposure disclosed: the research-only `models/nhl_r2` worker (not serving; see `scripts/matchup_o_report.py`) uses `icf_60` (blocked-inclusive individual Corsi rate) and a conversion ratio (`pbp_sog/icf`) in its own SOG models on an older panel/design; this round's construct is the rolling prior on-net share of *unblocked* attempts `iff` in the `fs_nhl` full-season walk-forward panel, which has never been scored. `research/nhl_factors/FEATURES.md` documents `rink_sog` (arena recording bias) and no `shot_acc_prior`; `research/NEGATIVE_RESULTS.md` and `research/model_continuous/*.md` contain no `shot_acc_prior` test; `LOOK_LEDGER.jsonl` has 0 rows with `shot_acc` or `iff`.
- No sample exists in `research/model_continuous/LOOK_LEDGER.jsonl` under the new sample id below (`check_planned_looks` reports existing 0, planned 3, remaining 3).

Strongest pre-registered counterargument: on-net accuracy is mostly noise over a 20-game window (SD of the shrunk share 2.6 pp, only 0.53 SD per 5 pp), and the closing prop market already prices both shot volume and shooting talent; conditional on the prior SOG rate or closing price, any residual accuracy signal is tiny, so a null result is the expected outcome. The 2026-27 box fold is early-season only and small (2,194 rows / 193 games). The panel uses vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks, and 0 real-Kalshi comparisons are scored.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_dataset.parquet` (161,297 box skater-game rows, 4,481 games, seasons 2023-24..2026-27 through 2026-12-15; `y_goals`, `y_sog`, `y_points`, `toi_prior`, `cur_toi`, `point_rate60_prior`, `sog_rate60_prior`, `iff`, `start_dt`).
- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (14,298 rows; `player_points`, `player_shots_on_goal`; `y=1` iff over hit; `market_p` = bookmaker closing over probability; `modal` marks the main line).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27

## Models (fitted per fold on training seasons only)

- **Contracts SOG (primary priced look):** logistic `y ~ 1 + logit(market_p)` (baseline) vs challenger `+ ac1`, on all eligible `player_shots_on_goal` contract rows (modal and alt lines). Report the residual `ac1` coefficient (log-odds per +5 pp prior on-net accuracy) per fold.
- **Box SOG:** Poisson GLM with offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `ac1`.
- **Box points:** Poisson GLM with offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `ac1`.
- Contracts points uses the same logistic contrast, descriptive only.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_sog_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline) on eligible SOG contract rows across the 3 test folds; negative = challenger better.
2. `box_sog_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline) on box SOG; positive = challenger better.
3. `box_points_dLL_per_row` — same for box points; positive = challenger better.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261233); normal-approximation p from bootstrap SE; Holm across the 3 looks. Per-fold, contracts-points, and any fixed-threshold descriptives (low `shot_acc_prior <= 0.655`, mid, high `>= 0.685`) are descriptive and not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score or panel signal; a market edge requires a negative contracts-SOG ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 (and a negative residual `ac1` coefficient in the pre-registered direction) and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
