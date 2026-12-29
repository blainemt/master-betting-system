# Round 514 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-23 PT
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 14 / 15 / 19 and P1–P6 are DONE or BLOCKED. P1 is locked BLOCKED and was not picked.
- Post-Dec-18 forward-tracker shadow validation: `research/forward_tracker/results.jsonl` has **no new settled PT dates** since round 510's Dec 19/21/22 cohort (checked in round 513: the only settled ticker dated after 2026-12-22 is one NCAAB game-line ticker, `KXNCAAMBGAME-26DEC23ALSTHAW-HAW`, 2026-12-23). Rescoring the Dec 19/21/22 cohort would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture was not reopened.

## Factor (genuinely new at player-prop coefficient level)

**Own-team faceoff win percentage (`fo_pct`).** Definition in `research/nhl_factors/FEATURES.md`: team faceoff win % EWMA, **PRIOR** clock (computed only from team games strictly before the target game; built by `research/freebuff_runs/fs_nhl_build.py` and present in both full-season parquet panels). Value is a share in [0,1] (contracts panel range 0.350–0.630, mean 0.503).

Hypothesis: teams that win more faceoffs hold more puck possession and generate more attack time, so their skaters accumulate more points and shots on goal than the closing prop market prices. Pre-registered direction: **positive** residual coefficient per +1 percentage point (0.01) of faceoff win share (challenger over-probability log-odds rises with `fo_pct`, controlling for the market; box expected points/SOG rises with `fo_pct`). Variable used in the models: `fo1 = (fo_pct - 0.50) * 100`, i.e. per +1 pp of faceoff win share.

Novelty / prior-look disclosure:
- Absent from `engine/` production code, from the full-season prop study feature list (`fs_nhl_eval.py` FEATURES lines 38–54 do not include `fo_pct`), and from rounds 511 (`pdo10`), 512 (`pull_secs`) and 513 (`pens_drawn`).
- `models/nhl_situ` *game-market* G-list and *player-prop* tests P01–P15 are: rink_sog, oz_share, miss_toi, ref_rate×pp_share, o_block_rate, o_goalie_b2b, impl_vs_form, pp_promo, bottom_share, divisional, travel flag. `fo_pct` was extracted as a candidate feature in `models/nhl_situ/features.py` but was not tested as an isolated prop factor.
- No `fo_pct` sample row exists in `research/model_continuous/LOOK_LEDGER.jsonl`. New sample id below.
- The full-season panel is shared with rounds 511–513, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: faceoff win percentage is a public team trait with modest game-to-game persistence (team-level EWMA SD is small) and correlates with team quality; closing prop prices already embed team strength, possession and line deployment, so any residual signal may vanish or flip sign, as happened for `pull_secs` and `pens_drawn` in rounds 512–513. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `fo_pct` is present (box 2026-27 rows without `fo_pct` are excluded).

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `fo1 = (fo_pct - 0.50) * 100` (per +1 pp faceoff win share). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `fo1`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `fo1`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261224); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
