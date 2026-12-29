# Round 527 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing; no `data/*ledger*` / `data/*union*` artifact exists).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; the daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked. P2 is DONE for paper replay and BLOCKED for production enable.
- **Prospective post-Dec-18 real-ask shadow validation is NOT scoreable this round.** A read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 ~17:16 PT (file mtime 2026-12-25 10:12 PT) finds **30,802 rows**; the only settled ticker sides with a ticker date after 2026-12-23 are **3 Dec 25 PT ticker-sides from one game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`, all `result=yes`; SAS@NYK early alt rungs). Dec 24 PT had no NBA/NHL/NCAAB slate. Three sides from one in-progress game cannot reopen the frozen `engine/shadow_fixes.py` shadow evaluation; round 521 already scored the Dec 23 PT slice (2,116 exposed dedup pre-tip legs, 24 games); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- Round 527 had no partial work (only PROMPT/freebuff files).

## Factor (new construction; prior-timed team travel-load)

**Team prior-7-day cumulative travel load (`travel7`)** — the sum of `travel_km` over the target player's **team's previous games that started strictly before the target game and within the 7 calendar days before the target game's start**, computed **strictly PRIOR** from `research/freebuff_runs/fs_nhl_dataset.parquet` (team-game rows: `gid, team, start_dt, travel_km`):

- For each team, team-game rows sorted by `start_dt`. For team-game *i*, window = team-games *j* with `start_dt[i] − 7 days ≤ start_dt[j] < start_dt[i]` (strictly before; a second game at the same start time cannot exist for one team).
- `travel7_i = sum(travel_km_j)` over that window; **eligibility**: at least **1** prior team-game in the window and **no missing** `travel_km` among those prior games; otherwise NaN.
- `travel_km` is the team's travel distance to that game (0 for the home team; away trips are hundreds to thousands of km). The target game's own `travel_km` is **not** included in `travel7` (only strictly prior games).
- Model variable: `tw1 = (travel7 − 2000.0) / 1000.0` = the team's cumulative prior-7-day travel, **per +1,000 km above 2,000 km** (panel mean ≈ 2,179 km, SD ≈ 1,553 km in contracts; ≈ 2,269 km / 1,559 km in box).

Panel preflight (feature-only, no outcome direction opened; read-only):
- Contracts usable rows (non-missing `y`, `market_p`, `travel7`): **13,517 rows / 375 games / 291 dates** — points **7,153** (2023-24 2,008; 2024-25 1,422; 2025-26 1,482; 2026-27 2,241), SOG **6,364** (1,584; 1,426; 1,448; 1,906).
- Box usable rows (non-missing `travel7`, `toi_prior`, rate prior, outcome): **140,207 rows / 3,972 games** (2023-24 43,861/1,250; 2024-25 45,335/1,279; 2025-26 45,683/1,286; 2026-27 5,328/157). `travel_km` is missing for most 2026-27 games after 2026-10-20, so the 2026-27 test fold is the early-season subset (same coverage pattern as round 524's `opp_en_ga`).

Hypothesis: compressed travel schedules (a high cumulative 7-day team travel load) are a physical-fatigue dose. A fatigued team skates fewer effective shifts and generates less attack; target skaters on that team should produce fewer points and fewer shots on goal than the closing market / prior-rate baseline implies.

Pre-registered direction:
- **Points over-probability (primary): negative** residual coefficient per +1,000 km `travel7` (high prior-travel teams have lower actual over-rate than the calibrated closing-market baseline implies; low prior-travel teams higher). Box expected points per game also **decrease** with `travel7` beyond `point_rate60_prior * toi_prior / 60`.
- **SOG: negative** as well (fatigue reduces shot volume). Treated as a second directional look (positive ΔLL = challenger better, negative = worse).

Novelty / prior-look disclosure:
- The rolling 7-day cumulative team travel construct `travel7` is **new**: absent from production NHL code (`models/v2/nhl/core.py` has only rest/b2b; `models/v2/nhl/v3_features.py` has single-game `travel_km`), absent from `research/freebuff_runs/fs_nhl_eval.py` FEATURES and `fs_gbdt_nhl.py` FEATS (which have single-game `travel_km`, `rest`, `b2b`, `three_in_four`, `trip_idx` and team rolling gf/ga/sog10, but no travel accumulation), and not tested in rounds 511–526 (`pdo10, pull_secs, pens_drawn, fo_pct, close_tot, ppg_for, shot_minus_goal, opp_ppg_against, en_gf, comeback, opp_pull_secs, opp_pdo10, opp_en_ga, finish_luck`) or round 525 (NFL `ypr1`).
- Prior exposure disclosed: (i) `research/NEGATIVE_RESULTS.md` (Oct 21 2026) records single-game `travel_distance:incremental` on NHL player_points pseudo-lines, p=0.0075, BH discovery only / unconfirmed, final season already examined, not shipped, and `travel_distance:residual` rejected p=0.227 — an existing-feature check, not a cumulative travel-load test; its sample is not reused; (ii) `research/model_continuous/nightly_2026-12-09/` fitted a CBB game-line schedule-fatigue model (rest, games in last 4/7 days, road streak) for CBB totals/margins — different sport, market and rest/density-only features (no travel distance); (iii) single-game `travel_km`/`b2b`/`rest` appear as covariates in the Dec-2026 research feature lists and `LOOK_LEDGER.jsonl` has exposed `klegs_rest_b2b_nov6_27` looks on Nov real Kalshi legs — none isolates prior-7-day cumulative travel on skater props.
- No `team_travel7` sample exists in `research/model_continuous/LOOK_LEDGER.jsonl` (grep count 0; `check_planned_looks` on the new sample id reports 0 existing looks). New sample id below.

Strongest pre-registered counterargument: single-game travel fatigue and rest are public and already priced into team and prop closing markets; team travel is a shared team-level trait (effective sample ≈ 375 contract games / 3,972 box games, though the priced panel has only ~284 test games), so any one-skater effect is tiny and power is low. Travel volume is partly a proxy for schedule/opponent quality and home/away mix, which the market prices. The panel uses vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. A null result is the expected outcome.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (14,298 rows; `player_points`, `player_shots_on_goal`; `y=1` iff over hit; `market_p` = bookmaker closing over probability; `modal` marks the main line).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (161,297 box skater-game rows, 4,481 games, seasons 2023-24..2026-27 through 2026-12-15; `y_goals`, `y_sog`, `y_points`, `toi_prior`, `point_rate60_prior`, `sog_rate60_prior`, `travel_km`, `start_dt`).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27

## Models (fitted per fold on training seasons only)

- **Contracts (points; primary look):** logistic `y ~ 1 + logit(market_p)` (baseline) vs challenger `+ tw1`, on all eligible `player_points` contract rows (modal and alt lines). Report the residual `tw1` coefficient (log-odds per +1,000 km prior-7-day travel) per fold.
- **Box points:** Poisson GLM with offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `tw1`.
- **Box SOG:** Poisson GLM with offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `tw1`.
- Contracts SOG is evaluated and reported as a **descriptive specificity check only** (not in the registered Holm family).

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_points_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline) on eligible points contract rows across the 3 test folds; negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline) on box points; positive = challenger better.
3. `box_sog_dLL_per_row` — same for box SOG; positive = challenger better.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261231); normal-approximation p from bootstrap SE; Holm across the 3 looks. Per-fold, contracts-SOG, and any tercile breakdowns are descriptive and not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score or panel signal; a market edge requires a negative contracts-points ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 (and a negative residual `tw1` coefficient in the pre-registered direction) and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
