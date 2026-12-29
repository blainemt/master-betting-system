# Round 523 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-24 PT (2026-12-24 UTC)
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked.
- Post-Dec-18 forward-tracker shadow validation: round 521 scored the fresh Dec 23, 2026 PT slice (2,116 exposed dedup pre-tip legs, 24 games; 0 overlap with MR-60 Dec 3–18 and round 510 Dec 19–22). Read-only scan of `research/forward_tracker/results.jsonl` on 2026-12-24 10:28 AM PT: **0 settled tickers with ticker date after 2026-12-23** (Dec 23 = 2,157 rows; post-Dec-23 = none). Rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).

## Factor (genuinely new at opponent-prop coefficient level)

**Opponent prior-10-game PDO (`opp_pdo10`).** `pdo10` = team shooting percentage plus save percentage over the team's previous up-to-10 games (minimum 5 prior games), minus 1.000, from `research/nhl_factors/FEATURES.md`; clock: **PRIOR** (built into `fs_nhl_*` by `research/freebuff_runs/fs_nhl_build.py` and mirrored to the opponent through the `opp_pdo10` merge on `opp`). This round uses the opponent mirror, not the target team's own value.

Panel values (raw decimal; ×100 = percentage points): contracts mean 0.00117, SD 0.03294 (range −0.12419 to 0.09876); box mean 0.00012, SD 0.03149 (range −0.12419 to 0.10702). Model variable: `op1 = 100.0 * opp_pdo10` = opponent prior-10 PDO in percentage points above 0 (0 = opponent at exactly 1.000 sh%+sv%; 1 unit = 1 pp PDO; panel SD ≈ 3.2–3.3 pp).

Hypothesis: an opponent with high prior PDO has been finishing above expectation and/or saving above expectation (hot goalie); mean reversion implies the opponent's save percentage regresses down (target skaters score more) and the opponent's shooting regresses down (target team faces fewer goals), so target skaters' points over-probability should rise. Pre-registered direction: **positive** residual coefficient per +1 pp `opp_pdo10` (challenger over-probability log-odds rises with `op1`, controlling for the market; box expected points/SOG rises with `op1`). The point signal is expected to be at least as strong as SOG (goals/assists, not proportionally more shots).

Novelty / prior-look disclosure:
- Absent from `engine/*.py` production code (grep: 0 matches), absent from the full-season prop study feature list (`fs_nhl_eval.py`), and absent from `fs_gbdt_nhl.py` FEATS.
- Round 511 tested the **own-team** `pdo10` on the same panel (box points signal, no edge over calibrated market, contracts ΔBrier +0.0000665 Holm p 0.682); this round tests the **opponent** `opp_pdo10` mirror, a distinct variable and mechanism (opponent luck regression → target scoring). Prior research exposure disclosure: `opp_pdo10` appears as one of dozens of covariates in five small exposed Dec-2026 research GBDT feature lists (`ext007_build_panel.py`, `ext007_walkforward.py`, `fbq149_*`, etc.), matching the prior-exposure profile of `pdo10` noted in round 511; no isolated OOS skater-prop coefficient or price test exists (`research/library/FACTORS_NHL_EFFECTS.md`: "Unknown; no isolated price test verified").
- Not tested in rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`), 514 (`fo_pct`), 515 (`close_tot`), 516 (`ppg_for`), 517 (`shot_minus_goal`), 518 (`opp_ppg_against`), 519 (`en_gf`), 520 (`comeback`) or 522 (`opp_pull_secs`).
- No `opp_pdo10` sample exists in `research/model_continuous/LOOK_LEDGER.jsonl` (grep count 0; `check_planned_looks` reports 0 existing looks). New sample id below.
- The full-season panel is shared with rounds 511–522, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: PDO mean reversion is public and already priced into closing team and player-prop markets; the opponent's prior-10 PDO is a noisy team-level trait (team-games effective sample ≈ 284 test games) shared by all skaters in a game, and high opponent PDO also correlates with opponent team quality/goaltending that the closing market already prices. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. With game-cluster n ≈ 284 test games, power is low.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

Read-only metadata preflight (no outcome direction opened): contracts usable rows requiring non-missing `y`, `market_p`, `opp_pdo10`: **14,057 rows / 382 games** (2023-24 3,782 / 98 / 96 dates; 2024-25 3,035 / 96 / 96; 2025-26 3,093 / 92 / 92; 2026-27 4,147 / 96 / 14 dates). Stats: points 7,442, SOG 6,615. Box usable rows requiring non-missing `opp_pdo10`, `toi_prior`, rate prior, outcomes: **144,040 rows / 4,009 games** (2023-24 44,346 / 1,237 / 172 dates; 2024-25 47,135 / 1,312 / 178; 2025-26 47,231 / 1,312 / 167; 2026-27 5,328 / 148 / 22 dates).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `opp_pdo10` is present (box 2026-27 rows without `opp_pdo10` are excluded; contracts Oct 7–20 2026 only).

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `op1 = 100.0 * opp_pdo10` (per +1 pp). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `op1`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `op1`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261227); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
