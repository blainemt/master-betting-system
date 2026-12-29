# Round 522 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-24 PT (2026-12-24 UTC)
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 14 / 15 / 19 and P1–P6 are DONE or BLOCKED. P1 is locked BLOCKED and was not picked.
- Post-Dec-18 forward-tracker shadow validation: round 521 scored the fresh Dec 23, 2026 PT slice (2,116 exposed dedup pre-tip legs, 24 games; 0 overlap with MR-60 Dec 3–18 and round 510 Dec 19–22). Read-only scan of `research/forward_tracker/results.jsonl` on 2026-12-24 PT: **0 settled tickers with ticker date after 2026-12-23** (Dec 23 = 2,108 settled tickers; post-Dec-23 = none). `log.jsonl` tail holds 441 post-tip rows for tip date **2026-12-25**, not yet settled. Rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture was not reopened.

## Factor (genuinely new at player-prop coefficient level)

**Opponent goalie-pull aggressiveness (`opp_pull_secs`).** Definition in `research/nhl_factors/FEATURES.md`: `pull_secs` = seconds per game with own net empty while trailing in regulation P3 (excluding delayed-penalty pulls), EWMA half-life 20 games, tracking coach changes. Clock: **PRIOR** (computed only from team games started strictly before the target game; built into `fs_nhl_*` by `research/freebuff_runs/fs_nhl_build.py` and mirrored to the opponent through the `opp_pull_secs` merge on `opp`). This round uses the opponent mirror, not the target team's own value.

Panel values (contracts): mean 28.79, SD 15.41 (range 0.00 to 141.33; non-missing 14,235/14,298). Box panel mean 27.15, SD 14.06 (non-missing 146,415/161,297). Model variable: `op1 = (opp_pull_secs − 28.0) / 10.0`, i.e., per **+10 seconds** of opponent goalie-pull time above the ~28 s panel mean (0 = average opponent).

Hypothesis: an opponent whose coach pulls the goalie earlier/more often creates more 6-on-5 and empty-net time for the target team's skaters, raising target-skaters' late goals/assists (and shots). Pre-registered direction: **positive** residual coefficient per +10 s `opp_pull_secs` (challenger over-probability log-odds rises with `op1`, controlling for the market; box expected points/SOG rises with `op1`). The point signal is expected to be at least as strong as SOG (empty-net events produce goals/assists, not proportionally more shots).

Novelty / prior-look disclosure:
- Absent from `engine/*.py` production code (targeted grep: 0 matches), absent from the full-season prop study feature list (`fs_nhl_eval.py`), and absent from `fs_gbdt_nhl.py` FEATS.
- Round 512 tested the **own-team** `pull_secs` on the same panel (null/worse); this round tests the **opponent** `opp_pull_secs` mirror, a distinct variable and game mechanism (opponent net empty → target empty-net scoring).
- Not tested in rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`), 514 (`fo_pct`), 515 (`close_tot`), 516 (`ppg_for`), 517 (`shot_minus_goal`), 518 (`opp_ppg_against`), 519 (`en_gf`) or 520 (`comeback`).
- No `opp_pull_secs` sample exists in `research/model_continuous/LOOK_LEDGER.jsonl` (grep count 0; `check_planned_looks` reports 0 existing looks). New sample id below.
- The full-season panel is shared with rounds 511–520, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: goalie-pull behavior is public and observable, and any target-team empty-net effect is a rare, game-script event shared by all skaters in the game; closing player-prop markets already price team quality, opponent strength and the player's own scoring rate and TOI. `opp_pull_secs` also correlates with the opponent trailing often (weak or close-game teams), so a residual could be team-quality noise rather than a durable edge. With effective game-cluster n ≈ 284 test games, power is low. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

Read-only metadata preflight (no outcome direction opened): contracts usable rows requiring non-missing `y`, `market_p`, `opp_pull_secs`: **14,235 rows / 387 games** (2023-24 3,960 / —; 2024-25 3,035; 2025-26 3,093; 2026-27 4,147). Box usable rows requiring non-missing `opp_pull_secs`, `toi_prior`, rate prior, outcomes: **146,415 rows / 4,071 games** (2023-24 46,649; 2024-25 47,207; 2025-26 47,231; 2026-27 5,328).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `opp_pull_secs` is present (box 2026-27 rows without `opp_pull_secs` are excluded).

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `op1 = (opp_pull_secs − 28.0) / 10.0` (per +10 s). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `op1`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `op1`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261226); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
