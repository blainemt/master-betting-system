# Round 517 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-23 PT
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 14 / 15 / 19 and P1–P6 are DONE or BLOCKED. P1 is locked BLOCKED and was not picked.
- Post-Dec-18 forward-tracker shadow validation: `research/forward_tracker/results.jsonl` has **no new settled PT dates** since round 510's Dec 19/21/22 cohort. The only settled ticker with an embedded date after 2026-12-22 is **one NCAAB game-line ticker** (`KXNCAAMBGAME-26DEC23ALSTHAW-HAW`, 2026-12-23). Rescoring the Dec 19/21/22 cohort would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture was not reopened.

## Factor (genuinely new at player-prop coefficient level)

**Own-team process-vs-results shot-minus-goal share (`shot_minus_goal`).** Definition in `research/nhl_factors/FEATURES.md` and the full-season build: season-to-date team shot share minus goal share, both shrunk —
`(SF + 300)/(SF + SA + 600) − (GF + 30)/(GF + GA + 60)` — over the team's current-season games strictly before the target game (**PRIOR** clock). Positive values mean the team has out-shot opponents by more than it has out-scored them (strong underlying shot process, weaker finishing/results); negative values mean results have outrun the shot process. Values in the contracts panel: mean −0.0016, SD 0.0311, range −0.118 to +0.099; box panel mean 0.0000, SD 0.0315. Model variable: `smg_pp = shot_minus_goal × 100`, i.e. per **+1 percentage point** of shot-minus-goal share (0 = balanced process vs results).

Hypothesis: a team whose prior shot process is stronger than its goal results has more genuine shot-generation and positive scoring regression ahead; the closing player-prop market may under-adjust to this team process signal. Pre-registered direction: **positive** residual coefficient per +1 pp (challenger over-probability log-odds rises with `smg_pp` controlling for the market; box expected points/SOG rises with `smg_pp`).

Novelty / prior-look disclosure:
- Absent from `engine/` production code (grep: 0 `.py` files), absent from the full-season prop study feature list (`fs_nhl_eval.py` FEATURES), and absent from `fs_gbdt_nhl.py` FEATS.
- `models/nhl_situ` *game-market* G19 tests `d('shot_minus_goal')` on the moneyline only (home − away), not on player props. Its **player-prop** tests P01–P15 are: rink_sog, oz_share, miss_toi, ref_rate×pp_share, opp_block_rate, opponent goalie_b2b, team_impl_vs_form, pp_promo, bottom_share, divisional, travel flag; none includes shot-minus-goal share.
- Not tested in rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`), 514 (`fo_pct`), 515 (`close_tot`) or 516 (`ppg_for`). `pdo10` is team shooting percentage + save percentage over last 10 games; `shot_minus_goal` is a season-to-date shot-share minus goal-share process residual, a distinct construct.
- `shot_minus_goal` appears only as a data field / covariate in unrelated research scripts (`fbq149`, `fbq178`, `fbq205`, `fbq207`), not as an isolated full-season walk-forward player-prop coefficient test.
- No `shot_minus_goal` row exists in `research/model_continuous/LOOK_LEDGER.jsonl` (grep count 0). New sample id below.
- The full-season panel is shared with rounds 511–516, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: shot share and goal share are already reflected in the team's recent player goal/SOG rates and in closing player-prop prices; the shrinking (600 shots / 60 goals pseudo-count) makes the predictor slow-moving, so any residual signal may be co-movement with unmodelled team quality rather than an exploitable edge, and the coefficient can easily be swamped by game-cluster noise. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

Read-only metadata preflight (no outcome direction opened): contracts usable rows requiring non-missing `y`, `market_p` in (0,1), `shot_minus_goal`: 13,783 rows / 377 games (2023-24 3,895 / 101 games; 2024-25 2,869 / 91; 2025-26 2,971 / 89; 2026-27 4,048 / 96). Box usable rows requiring non-missing `shot_minus_goal`, `toi_prior`, rate prior, outcomes: 140,098 rows / 3,915 games (2023-24 45,498 / 1,269 games; 2024-25 45,497 / 1,270; 2025-26 45,503 / 1,269; 2026-27 3,600 / 107).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `shot_minus_goal` is present.

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `smg_pp = 100 * shot_minus_goal` (per +1 percentage point). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `smg_pp`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `smg_pp`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261225); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
