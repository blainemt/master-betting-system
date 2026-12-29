# Round 518 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-23 PT (2026-12-24 UTC)
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 14 / 15 / 19 and P1–P6 are DONE or BLOCKED. P1 is locked BLOCKED and was not picked.
- Post-Dec-18 forward-tracker shadow validation: round 510 scored the Dec 19/21/22 settled cohort; the only settled ticker with an embedded date after 2026-12-22 is one Dec-23 NCAAB game-line ticker. Rescoring Dec 19–22 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture was not reopened.

## Factor (genuinely new at player-prop coefficient level)

**Opponent penalty-kill weakness (`opp_ppg_against`): the opponent's own prior power-play goals allowed per game.** Definition in `research/nhl_factors/FEATURES.md` and the full-season build: the target opponent's EWMA (half-life 20 games) of power-play goals it has conceded per game, **PRIOR** clock (team games strictly before the target game; merged read-only from `games_analysis` team factors by `research/freebuff_runs/fs_nhl_build.py`).

Panel values (contracts): mean 0.6925, SD 0.2534 per game (range spans 0 to ~4). Box panel mean 0.6977, SD 0.2982. Model variable: `opp_pk = opp_ppg_against − 0.70`, i.e. per **+1.0 power-play goal allowed per game** above the ~0.70 panel mean (0 = average opponent penalty kill).

Hypothesis: skaters facing an opponent whose penalty kill has conceded more power-play goals per game get more power-play opportunity and scoring than the closing player-prop market prices. Pre-registered direction: **positive** residual coefficient per +1.0 opp_ppg_against (challenger over-probability log-odds rises with `opp_pk` controlling for the market; box expected points/SOG rises with `opp_pk`).

Novelty / prior-look disclosure:
- Absent from `engine/` production code (grep: 0 files), absent from the full-season prop study feature list (`fs_nhl_eval.py` FEATURES), and absent from `fs_gbdt_nhl.py` FEATS.
- Not tested in rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`), 514 (`fo_pct`), 515 (`close_tot`), 516 (`ppg_for`, own-team PP goals for — different side of special teams: own PP offense vs opponent PK weakness) or 517 (`shot_minus_goal`).
- The Oct 21 `models/nhl_situ` prop tests P01–P15 are: rink_sog, oz_share, miss_toi, ref_rate×pp_share, opp_block_rate, opponent goalie_b2b, team_impl_vs_form, pp_promo, bottom_share, divisional, travel flag; none is `opp_ppg_against`.
- `opp_ppg_against` appears only as a covariate in exposed Dec-2026 research GBDT feature lists (`fbq090`, `fbq149`, `fbq178`, `fbq205`, `fbq207`, `fbq366`, `fbq385`) and `models/nhl_situ` game-market features, not as an isolated full-season walk-forward player-prop coefficient test.
- No `opp_ppg_against` row exists in `research/model_continuous/LOOK_LEDGER.jsonl` (grep count 0). New sample id below.
- The full-season panel is shared with rounds 511–517, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: the opponent's penalty-kill rate is public strength information already reflected in closing team and player-prop markets; the opponent PK signal is game-level and shared by every skater in the game (effective game-cluster n ≈ 276 test games), and its co-movement with opponent quality may swamp a small residual. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

Read-only metadata preflight (no outcome direction opened): contracts usable rows requiring non-missing `y`, `market_p` in (0,1), `opp_ppg_against`: **14,235 rows / 387 games** (2023-24 3,960 / 103; 2024-25 3,035 / 96; 2025-26 3,093 / 92; 2026-27 4,147 / 96, 14 dates). Box usable rows requiring non-missing `opp_ppg_against`, `toi_prior`, rate prior, outcomes: **146,415 rows / 4,071 games** (2023-24 46,649 / 1,299; 2024-25 47,207 / 1,312; 2025-26 47,231 / 1,312; 2026-27 5,328 / 148).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `opp_ppg_against` is present.

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `opp_pk = opp_ppg_against − 0.70` (per +1.0 PP goal allowed per game). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `opp_pk`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `opp_pk`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261225); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
