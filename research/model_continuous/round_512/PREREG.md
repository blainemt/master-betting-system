# Round 512 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-23 PT
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; daily reliability refresh already exists).
- CURRENT 4 / 8 / 14 / 15 / 19 and P1–P6 are DONE or BLOCKED. P1 is locked BLOCKED and was not picked.
- Post-Dec-18 forward-tracker shadow validation: `research/forward_tracker/results.jsonl` has **no new settled PT dates** since round 510. All 462 new result lines since then are Dec 22 tickers already inside the Dec 19/21/22 cohort scored by round 510. Rescoring that cohort would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture was not reopened.

## Factor (genuinely new at player-prop level)

**Own-team goalie-pull aggressiveness (`pull_secs`).** Definition from `research/nhl_factors/FEATURES.md`:
seconds per game with own net empty while trailing in regulation P3 (excluding delayed-penalty pulls), EWMA half-life 20 games, tracking coach changes. Clock: **PRIOR** (computed only from team games started strictly before the target game; merged read-only from the team table by `research/freebuff_runs/fs_nhl_build.py`).

Hypothesis: teams whose coach pulls the goalie earlier/more create more 6-on-5 time and more empty-net scoring events; own-team skaters accumulate late SOG and points above what the closing prop market prices. Pre-registered direction: **positive** residual coefficient per +10 seconds of pull_secs (challenger over-probability log-odds rises with pull_secs, controlling for the market).

Novelty / prior-look disclosure:
- Absent from `engine/` production code, from the full-season prop study feature lists, and from round 511's baseline (round 511 tested only `pdo10`).
- `models/nhl_situ` (Oct 2026) tested `pull_secs` only as part of `fav_en_combo` on the **puck line** game market (G15), and did **not** test it on player props (prop tests P01–P15 are: rink_sog, oz_share, miss_toi, ref_rate×pp_share, o_block_rate, o_goalie_b2b, impl_vs_form, pp_promo, bottom_share, divisional, travel flag). No `pull_secs` row exists in `research/model_continuous/LOOK_LEDGER.jsonl`.
- The full-season panel is shared with round 511 but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: goalie-pull tendency is public and likely already embedded in closing prices; `pull_secs` correlates with team quality/trailing frequency (weaker teams trail more), so any residual signal may reflect underpriced team script rather than a durable exploitable edge. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

`pdo10` folds copied unchanged:
- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `pull_secs` is present (box 2026-27 rows without `pull_secs` are excluded).

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `pull_10 = pull_secs/10`. Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `pull_10`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `pull_10`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261223); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.

## Addendum (2026-12-23 PT, after pre-registration, before outcome review)

The live forward tracker appended rows while this round ran. As of verification, `results.jsonl` now contains exactly **one** settled ticker with an embedded date after 2026-12-22: `KXNCAAMBGAME-26DEC23ALSTHAW-HAW` (an NCAAB game-line contract). This is not a scoreable prop/full-ladder cohort and does not reopen the post-Dec-18 shadow validation increment. The factor test in this round uses only the read-only full-season 2023-24..2026-27 NHL parquets and is unaffected.
