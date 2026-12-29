# Round 524 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-25 PT (2026-12-25 UTC)
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked.
- Post-Dec-18 forward-tracker shadow validation is **not scoreable this round**: a read-only scan of `research/forward_tracker/results.jsonl` on 2026-12-25 finds 30,799 rows, 30,423 finalized, max settled ticker date **2026-12-23** (2,157 ticker rows on Dec 23; **0 settled tickers with ticker date after 2026-12-23**). Dec 24 PT (Christmas Eve) had no NBA/NHL/NCAAB slate; `log.jsonl` holds pre-tip rows for tip date 2026-12-25 only. Round 521 already scored the Dec 23 PT slice (2,116 exposed dedup pre-tip legs, 24 games; 0 overlap with MR-60 Dec 3–18 and round 510 Dec 19–22). Rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- Round 524 had no partial work.

## Factor (last remaining untested trait in the round 511–523 team-property series)

**Opponent prior empty-net goals against per game (`opp_en_ga`).** Definition in `research/nhl_factors/FEATURES.md`: empty-net goals conceded per game, EWMA hl=20, strictly **PRIOR** clock (built into `fs_nhl_*` by `research/freebuff_runs/fs_nhl_build.py` and mirrored from the team's own `en_ga` onto `opp_en_ga` through the opponent merge on `opp`). Round 519 tested the target team's own empty-net goals **for** (`en_gf`); no prior round tested `en_ga` or the opponent mirror `opp_en_ga`.

Panel values (raw goals per game): contracts mean **0.1948**, SD **0.1380** (range 0.0000–1.8661); box mean **0.1999**, SD **0.1415** (range 0.0000–2.0000). Model variable: `oe1 = (opp_en_ga − 0.20) / 0.10` = opponent prior empty-net goals conceded per game in units of **+0.10 goals/game** (0 = opponent at 0.20 EN goals conceded per game; 1 unit = +0.10; panel SD ≈ 1.4 units).

Hypothesis: an opponent with high prior `opp_en_ga` has frequently been trailing late in games and conceding into an empty net (a weak or frequently trailing team, and also a team whose games reach empty-net states). Implication: target team leads late more often and target skaters get empty-net goal opportunities (an empty-net goal counts as a goal/point and as a shot on goal for the shooter), so target skaters' points over-probability should rise. Pre-registered direction: **positive** residual coefficient per +0.10 `opp_en_ga` (challenger over-probability log-odds rises with `oe1`; box expected points/SOG rises with `oe1`). The point signal is expected to be at least as strong as SOG (EN goals are goals/assists, not proportionally more shots).

Novelty / prior-look disclosure:
- Absent from `engine/*.py` production code (grep: 0 matches), absent from the full-season prop study feature list (`fs_nhl_eval.py`), and absent from `fs_gbdt_nhl.py` FEATS.
- No matched factor-specific test against executable NHL odds or closing prices was verified in `research/library/FACTORS_NHL_EFFECTS.md` (empty-net scoring entries are recording/strategy estimates, not prop pricing tests).
- Prior research exposure disclosure: `opp_en_ga` appears as one of dozens of covariates in two small exposed Dec-2026 research feature lists (`ext007_build_panel.py` feature lists; `fbq149_cross_sport_efron_npmle_nfl_nhl.py`), the same prior-exposure profile as own `pdo10` (round 511) and `opp_pdo10` (round 523); no isolated OOS skater-prop coefficient or price test exists.
- No `opp_en_ga` sample exists in `research/model_continuous/LOOK_LEDGER.jsonl` (grep count 0; `check_planned_looks` on the new sample id reports 0 existing looks). New sample id below.
- Not tested in rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`), 514 (`fo_pct`), 515 (`close_tot`), 516 (`ppg_for`), 517 (`shot_minus_goal`), 518 (`opp_ppg_against`), 519 (`en_gf`), 520 (`comeback`), 522 (`opp_pull_secs`) or 523 (`opp_pdo10`).
- The full-season panel is shared with rounds 511–523, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: empty-net goals against is a low-count, noisy team outcome driven mostly by how often a team trails late (team quality and score state), which the closing market already prices into team totals, moneylines and player props. `opp_en_ga` is a shared team-level trait (team-games effective sample ≈ 284 test games) with small expected effect on any one skater. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. With game-cluster n ≈ 284 test games, power is low; a null result is the expected outcome.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

Read-only metadata preflight (no outcome direction opened): contracts usable rows requiring non-missing `y`, `market_p`, `opp_en_ga`: **14,235 rows / 387 games** (2023-24 3,960 / 103 / 101 dates; 2024-25 3,035 / 96 / 96; 2025-26 3,093 / 92 / 92; 2026-27 4,147 / 96 / 14 dates). Stats: points 7,537, SOG 6,698. Box usable rows requiring non-missing `opp_en_ga`, `toi_prior`, rate prior, outcomes: **146,415 rows / 4,071 games** (2023-24 46,649 / 1,299 / 182 dates; 2024-25 47,207 / 1,312 / 178; 2025-26 47,231 / 1,312 / 167; 2026-27 5,328 / 148 / 22 dates).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `opp_en_ga` is present (box 2026-27 rows without `opp_en_ga` are excluded; contracts Oct 7–20 2026 only).

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `oe1 = (opp_en_ga − 0.20) / 0.10` (per +0.10 EN goals against/game). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `oe1`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `oe1`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261228); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
