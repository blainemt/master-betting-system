# Round 516 — Pre-registration (written before scoring outcomes)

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

**Own-team power-play goals for per game (`ppg_for`).** Definition in `research/nhl_factors/FEATURES.md` and the full-season build: the team's own power-play goals scored per game, EWMA half-life 20 games, **PRIOR** clock (team games strictly before the target game; merged read-only from the team table by `research/freebuff_runs/fs_nhl_build.py`). Values in the contracts panel: mean 0.708, SD 0.330, range 0–3.798; box panel mean 0.685, SD 0.300, range 0–4.0. Model variable: `ppgf = ppg_for − 0.70`, i.e. per **+1.0 power-play goal for per game** above the ~0.70 panel mean.

Hypothesis: teams with a more productive power play generate more skater points and shots on goal; the closing player-prop market may under-adjust to the team's special-teams scoring rate. Pre-registered direction: **positive** residual coefficient per +1.0 PP goal for per game (challenger over-probability log-odds rises with `ppgf` controlling for the market; box expected points/SOG rises with `ppgf`).

Novelty / prior-look disclosure:
- Absent from `engine/` production code (grep: 0 files), absent from the full-season prop study feature list (`fs_nhl_eval.py` FEATURES), and absent from `fs_gbdt_nhl.py` FEATS.
- `models/nhl_situ` *game-market* G23 tests `st_sum = ppg_for + ppg_against` (both teams, total market), not `ppg_for` alone and not on player props. Its **player-prop** tests P01–P15 are: rink_sog, oz_share, miss_toi, ref_rate×pp_share, opp_block_rate, opponent goalie_b2b, team_impl_vs_form, pp_promo, bottom_share, divisional, travel flag; none includes power-play scoring rate.
- Not tested in rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`), 514 (`fo_pct`) or 515 (`close_tot`).
- `ppg_for` appears only as a data field / covariate in unrelated research scripts (`fbq149`, `fbq178`, `fbq205`, `fbq207`, `ppa004`, `fbq_cos061` tactical-spec build) and in the exploratory Scout #361 2026-27 power-play-regime note (`research/web_scout/scout361_nhl_pp_regime.py`), not as an isolated full-season walk-forward player-prop coefficient test.
- No `ppg_for` row exists in `research/model_continuous/LOOK_LEDGER.jsonl` (grep count 0). New sample id below.
- The full-season panel is shared with rounds 511–515, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: team power-play scoring rate is a public, persistent team trait that correlates with team quality and top-unit personnel; closing prop prices already embed team strength, PP1 deployment and opponent penalty-kill, so any residual signal may be co-movement with unmodelled team quality rather than an exploitable edge, and the coefficient can easily be swamped by game-cluster noise. Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

Read-only metadata preflight (no outcome direction opened): contracts usable rows requiring non-missing `y`, `market_p` in (0,1), `ppg_for`: 14,235 rows / 387 games (2023-24 3,960 / 105 games; 2024-25 3,035 / 96; 2025-26 3,093 / 92; 2026-27 4,147 / 96). Box usable rows requiring non-missing `ppg_for`, `toi_prior`, rate prior, outcome: 146,415 rows / 4,071 games (2023-24 46,649; 2024-25 47,207; 2025-26 47,231; 2026-27 5,328).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `ppg_for` is present.

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `ppgf = ppg_for − 0.70` (per +1.0 PP goal for per game). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `ppgf`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `ppgf`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261225); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
