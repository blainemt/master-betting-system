# Round 515 — Pre-registration (written before scoring outcomes)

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

**Closing game total environment (`close_tot`).** Definition: the game's closing consensus total goals line carried in the full-season panels (`fs_nhl_contracts_features.parquet` and `fs_nhl_dataset.parquet`), a game-level market context shared by all skaters in that game. Values in the contracts panel: 5.5, 6.0, 6.5 (range 5.5–6.5, mean 6.109); box panel: 5.5–7.5. Model variable: `tot1 = close_tot - 6.0`, i.e. per **+1.0 goal** of closing game total.

Hypothesis: player-prop closing lines may under-adjust to the game-total environment. A higher closing game total implies more expected goals and a faster/more open game, so skaters should accumulate more points and shots on goal than their individual prop closing probabilities imply. Pre-registered direction: **positive** residual coefficient per +1.0 goal (challenger over-probability log-odds rises with `close_tot` controlling for the market; box expected points/SOG rises with `close_tot`).

Novelty / prior-look disclosure:
- `close_tot` is absent from `engine/` production code (grep: 0 matches), absent from the full-season prop study feature list (`fs_nhl_eval.py` FEATURES lines 38–54 do not include `close_tot`), and absent from `fs_gbdt_nhl.py`.
- `close_tot` (with `close_p_ml`) appears as one covariate in the exposed Dec-2026 research feature lists of `research/freebuff_runs/fbq002_tail_risk.py` (NHL alt-leg tail-risk builder) and `fbq003_nhl_same_game_stacks.py`. It was **not** tested as an isolated player-prop coefficient in the Oct 21 NHL factor study (`research/nhl_factors/PREREG.md`: game-market tests G01–G26 and prop tests P01–P15 do not include game total as a prop factor), and it was not tested in rounds 511 (`pdo10`), 512 (`pull_secs`), 513 (`pens_drawn`) or 514 (`fo_pct`).
- No `close_tot` row exists in `research/model_continuous/LOOK_LEDGER.jsonl`. New sample id below.
- The full-season panel is shared with rounds 511–514, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: closing game totals are public pregame market information (game total market), and player prop closes are set with opponent, team strength, pace and game-total context already reflected; any cross-market lag may be zero or already priced. In addition, `close_tot` is coarse (three levels in contracts) and game-level, so the effective sample is only ~284 test games and the coefficient can easily be swamped by game-cluster noise. The `close_tot` value in the panel is a closing game-market line; timing relative to the prop snapshot is not guaranteed to be strictly earlier (same close-window caveat as other MKT fields). Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (player_points, player_shots_on_goal; `y=1` iff over hit; `market_p` = bookmaker closing over probability).
- `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games; `y_points`, `y_sog`).

Read-only metadata preflight (no outcome direction opened): contracts usable rows requiring non-missing `y`, `market_p` in (0,1), `close_tot`: 14,298 rows / 389 games (2023-24 4,023 / 105 games; 2024-25 3,035 / 96; 2025-26 3,093 / 92; 2026-27 4,147 / 96). Box usable rows requiring non-missing `close_tot`, `toi_prior`, rate prior, outcome: 146,862 rows / 4,080 games.

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27 rows where `close_tot` is present.

## Models (pre-registered)

- **Contracts (primary):** baseline logistic `y ~ 1 + logit(market_p) + is_sog`; challenger adds `tot1 = close_tot - 6.0` (per +1.0 goal). Unpenalized MLE.
- **Box points:** Poisson GLM, offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `tot1`.
- **Box SOG:** Poisson GLM, offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `tot1`.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline); negative = challenger better.
2. `box_points_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline); positive = challenger better.
3. `box_sog_dLL_per_row` — same for SOG.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261225); normal-approximation p from bootstrap SE; Holm across the 3 looks. Descriptive per-fold, per-stat, and coefficient breakdowns also reported, not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score signal; a market edge requires a negative contracts ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
