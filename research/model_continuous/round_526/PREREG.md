# Round 526 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-25 PT (2026-12-25 UTC)
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing; no `data/*ledger*` / `data/*union*` artifact exists).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; the daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked. P2 is DONE for paper replay and BLOCKED for production enable.
- **Prospective post-Dec-18 real-ask shadow validation is NOT scoreable this round.** A read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 ~16:15 PT finds 30,802 settled ticker rows (file mtime 2026-12-25 10:12 PT). The only settled ticker sides with a ticker date after 2026-12-23 are **3 Dec 25 PT ticker-sides from one game** (SAS@NYK: `KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`, all `result=yes`, settled ~17:57–18:11 UTC Dec 25); Dec 24 PT had no NBA/NHL/NCAAB slate. Three early alt-rung sides in one in-progress game cannot reopen the frozen `engine/shadow_fixes.py` shadow evaluation; round 521 already scored the Dec 23 PT slice (2,116 exposed dedup pre-tip legs, 24 games); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- Round 526 had no partial work (only PROMPT/freebuff files).

## Factor (new construction; prior-timed player-level finishing luck)

**Individual finishing luck (`finish_luck`)** — the player's own shooting percentage over his **previous up-to-10 games** minus his own shooting percentage over his **previous up-to-40 games**, both shrunk toward a fixed league finishing rate, computed **strictly PRIOR** from `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, `gid, pid, date, season, start_dt, y_goals, y_sog`):

- Rows sorted by `(pid, start_dt, gid)`; every rolling sum uses `shift(1)` inside the player group, so a target game's own result never enters its factor (only games that started strictly before the target game; a player cannot dress twice at the same start time).
- `G10, SOG10` = sums over the player's previous up-to-10 games; `G40, SOG40` = sums over the player's previous up-to-40 games (cross-season history in the box panel).
- `sh10 = (G10 + 30*0.10) / (SOG10 + 30)`; `shL = (G40 + 30*0.10) / (SOG40 + 30)`; `finish_luck = sh10 − shL` (proportion, so +0.05 = +5.0 percentage points of finishing luck above the player's own longer-run baseline).
- Eligibility (fixed before scoring): at least **5 prior player-games** and at least **5 SOG** in the prior-10 window; `finish_luck` otherwise NaN. Fixed constants: league finishing prior **0.10**, shrinkage pseudo-count **30 shots**. Model variable: `fl1 = (finish_luck − 0.0) / 0.05` = **per +5.0 pp** finishing luck above the player's longer-run baseline.
- Box-panel preflight distribution (feature-only, no outcomes): 149,588 eligible rows / 4,406 games; full-box prior-10-vs-prior-40 SD ≈ 0.0269 (range −0.074 to +0.054 at p1/p99). Contracts-panel usable distribution (feature-only): mean −0.0056, SD 0.0285, range −0.1189 to +0.0896 (see Data).

Hypothesis (regression to the mean in individual finishing): a player whose last ~10 games converted shots to goals well above his own longer-run rate (positive `finish_luck`) is on a finishing hot streak that will partly regress, while a cold finisher will partly rebound. The closing market prices the player's recent scoring and role; if it over-weights the hot/cold finishing streak, the residual over-probability falls with `finish_luck`.

Pre-registered direction:
- **Points over-probability (primary): negative** residual coefficient per +5.0 pp `finish_luck` (hot finishers have lower actual over-rate than the calibrated closing-market baseline implies; cold finishers higher). Box expected points per game also **decrease** with `finish_luck` beyond `point_rate60_prior * toi_prior / 60`.
- **SOG (specificity check): no directional prediction.** Finishing luck concerns goal conversion per shot, not shot volume; a null / near-zero effect is expected. Treated as a two-sided check (positive look-3 ΔLL = challenger better, negative = worse).

Novelty / prior-look disclosure:
- Absent from production NHL code (`models/v2/nhl/core.py`, `models/v2/nhl/v3_features.py`: no shooting-percentage/finishing-luck feature), absent from the full-season prop study feature list (`research/freebuff_runs/fs_nhl_eval.py` FEATURES list has `goal_rate60_prior/prior3/career` levels but no prior-10-vs-prior-40 shooting-% residual), and absent from the round 511–524 team-trait series (`pdo10, pull_secs, pens_drawn, fo_pct, close_tot, ppg_for, shot_minus_goal, opp_ppg_against, en_gf, comeback, opp_pull_secs, opp_pdo10, opp_en_ga`).
- Prior research exposure disclosed: (i) `research/NEGATIVE_RESULTS.md` line ~3340 records an Oct 30 O2 small-screen `finishing_residual` on 873 rows / 24 games / 3 dates that failed its joint-loss gate and was left OFF (its source files are not in this repo; the sample is not reused); (ii) `research/library/FACTORS_NHL_EFFECTS.md` E12–E14 discuss finishing reliability/shooting talent as a method note, not an isolated closing-price factor test.
- No sample in `research/model_continuous/LOOK_LEDGER.jsonl` (grep `finish_luck_skater` = 0; `check_planned_looks({new sample id: 3})` reports 0 existing looks). New sample id below.
- This is a player-level, prior-timed factor (round 524's "what to do next" recommended a non-team-context prior-timed player/situational factor if the full-season panel is used again).

Strongest pre-registered counterargument: the closing consensus price already reflects both the player's recent goal totals (which largely drive the main line) and his longer scoring record, and individual finishing luck is mostly noise; plus the box baseline's `point_rate60_prior` (a shrunk prior points/60) already absorbs part of recent finishing, so the incremental box signal should be tiny. The contracts panel has only 382 usable games / 298 dates and bookmaker closing-consensus probabilities (not Kalshi asks), so power is limited; a null result is the expected outcome.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (14,298 rows; `player_points`, `player_shots_on_goal`; `y=1` iff over hit; `market_p` = bookmaker closing over probability; `modal` marks the main line).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (161,297 box skater-game rows, 4,481 games, seasons 2023-24..2026-27 through 2026-12-15; `y_goals`, `y_sog`, `y_points`, `toi_prior`, `point_rate60_prior`, `sog_rate60_prior`).

Read-only metadata preflight (no outcome direction opened):
- Contracts usable rows (non-missing `y`, `market_p`, eligible `finish_luck`): **13,934 rows / 382 games / 298 dates** — points **7,362** (2023-24 2,112; 2024-25 1,501; 2025-26 1,562; 2026-27 2,187) and SOG **6,572** (1,646; 1,519; 1,524; 1,883).
- Box usable rows (eligible `finish_luck`, non-missing `toi_prior`, rate prior, outcome): **149,588 rows / 4,406 games** (2023-24 41,331; 2024-25 44,816; 2025-26 44,869; 2026-27 18,572).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27

## Models (fitted per fold on training seasons only)

- **Contracts (points; primary look):** logistic `y ~ 1 + logit(market_p)` (baseline) vs challenger `+ fl1`, on all eligible `player_points` contract rows (modal and alt lines). Report the residual `fl1` coefficient (log-odds per +5 pp finishing luck) per fold.
- **Box points:** Poisson GLM with offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `fl1`.
- **Box SOG:** Poisson GLM with offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `fl1`.
- Contracts SOG is evaluated and reported as a **descriptive specificity check only** (not in the registered Holm family).

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_points_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline) on eligible points contract rows across the 3 test folds; negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline) on box points; positive = challenger better.
3. `box_sog_dLL_per_row` — same for box SOG (specificity; positive = challenger better, two-sided).

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261230); normal-approximation p from bootstrap SE; Holm across the 3 looks. Per-fold, contracts-SOG, and any tercile breakdowns are descriptive and not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score or panel signal; a market edge requires a negative contracts-points ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 (and a negative residual `fl1` coefficient in the pre-registered direction) and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
