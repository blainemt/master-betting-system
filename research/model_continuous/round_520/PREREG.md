# Round 520 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-23 PT (2026-12-24 UTC)
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 14 / 15 / 19 and P1–P6 are DONE or BLOCKED. P1 is locked BLOCKED and was not picked.
- Post-Dec-18 forward-tracker shadow validation: round 510 scored the Dec 19/21/22 settled cohort. Read-only count of `research/forward_tracker/results.jsonl` on 2026-12-23 PT: settled tickers after 2026-12-22 = **1** (one Dec-23 NCAAB game-line ticker, `KXNCAAMBGAME-26DEC23ALSTHAW-HAW`); no new settled prop cohort. Rescoring Dec 19–22 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture was not reopened.

## Factor (genuinely new at player-prop coefficient level)

**Own-team comeback ability (`comeback`): the target team's shrunk EWMA share of games in which it trailed after two periods and still earned at least one point (point).** Definition in `research/nhl_factors/FEATURES.md` and `models/nhl_situ/features.py`: `(e + 20 * lrate) / (n + 20)` where `n` = prior games trailing after two periods, `e` = prior such games with ≥1 point earned, updated only after each game — strictly **PRIOR** clock (team games strictly before the target game; merged read-only from `games_analysis.pkl` team factors by `research/freebuff_runs/fs_nhl_build.py`).

Panel values (contracts): mean 0.2386, SD 0.0422 (range 0.1373 to 0.3698). Box panel mean 0.2351, SD 0.0436. Model variable: `cb1 = (comeback − 0.24) / 0.10`, i.e., per **+0.10 (10 percentage points)** of prior comeback rate above the ~0.24 panel mean (0 = average team).

Hypothesis: teams that have repeatedly come from behind after two periods to earn points play a more aggressive, higher-chance late-game style when trailing, so their skaters earn more late points and shots. Pre-registered direction: **positive** residual coefficient per +0.10 `comeback` (challenger over-probability log-odds rises with `cb1` controlling for the market; box expected points/SOG rises with `cb1`). The point signal is expected to be at least as strong as SOG (comebacks require goals, not just shots).

Novelty / prior-look disclosure:
- Absent from `engine/*.py` production code (targeted grep: 0 matches), absent from the full-season prop study feature list (`fs_nhl_eval.py` FEATURES lines 38–54), and absent from `fs_gbdt_nhl.py` FEATS.
- Not tested in rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`), 514 (`fo_pct`), 515 (`close_tot`), 516 (`ppg_for`), 517 (`shot_minus_goal`), 518 (`opp_ppg_against`) or 519 (`en_gf`).
- The Oct 21 `models/nhl_situ` **game-market** moneyline test G16 (`comeback_home − comeback_away`) used a both-teams differential on moneyline, not an isolated own-team `comeback` coefficient on skater props. Its **player-prop** tests P01–P15 are: rink_sog, oz_share (SOG/PTS), miss_toi (SOG/PTS), ref_rate×pp_share, opp_block_rate, opponent goalie_b2b, team_impl_vs_form, pp_promo, bottom_share, divisional, travel flag; none is `comeback`.
- `comeback` appears in the exposed `nhl_situ` feature list, not as an isolated full-season walk-forward player-prop coefficient test.
- No `comeback` sample exists in `research/model_continuous/LOOK_LEDGER.jsonl` (grep count 0; `check_planned_looks` reports 0 existing looks). New sample id below.
- The full-season panel is shared with rounds 511–519, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: comeback rate is a rare-event, shrunk 20-game EWMA (SD 0.042) built mostly from games where the team trailed after two periods, so it is noisy and partly reflects team quality, overtime luck and goaltending already embedded in the player's prior scoring rate, TOI, and the closing player-prop market. Most of a skater's points are scored in games that were not comebacks. The signal is game-level and shared by every skater in the game (effective game-cluster n ≈ 284 test games), so the test has low power for a small residual. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

Read-only metadata preflight (no outcome direction opened): contracts usable rows requiring non-missing `y`, `market_p` in (0,1), `comeback`: **14,298 rows / 389 games** (2023-24 4,023 / 105; 2024-25 3,035 / 96; 2025-26 3,093 / 92; 2026-27 4,147 / 96, 14 dates). Stats: points 7,572 rows, SOG 6,726 rows. Box usable rows requiring non-missing `comeback`, `toi_prior`, rate prior, outcomes: **147,005 rows / 4,084 games** (2023-24 47,221 / 1,312; 2024-25 47,225 / 1,312; 2025-26 47,231 / 1,312; 2026-27 5,328 / 148).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `comeback` is present.

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `cb1 = (comeback − 0.24) / 0.10` (per +0.10 comeback rate). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `cb1`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `cb1`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261225); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
