# Round 593 preregistration — zero-refit real-ask evaluation on the fresh never-scored 2026-12-28 PT NFL quote-time-log residual slice (new `alt_dist-v1` NFL serve)

**Written:** 2026-12-29 08:05 PT (2026-12-29 16:05 UTC), after the metadata-only preflight (`preflight_593.py` / `preflight_593.json`) and before any model-vs-outcome arithmetic for this cohort.

**Disclosure (exposed before PREREG):** during metadata-only checks of final-row availability in `data/raw/nfl_games.csv` and `data/raw/grading/espn_nfl_401873155.json`, the raw final score of NYG@DET (DET 17, NYG 10, total 27) was printed before this PREREG was written. No model-vs-outcome arithmetic (Brier, log loss, ROI, hit) was run before registration. Every score below is an **exposed diagnostic**, not a clean prospective score.

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–592; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No other OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data this round.
- **Priority queue (a)/(3) & round 592 next-step:** prospective post-Dec-18 real-ask validation of the frozen `engine/shadow_fixes.py` rules and of the new `alt_dist-v1` NFL serve. At 07:46 PT on 2026-12-29 the newest quote-time-log snapshots (`snap_20261229T0330Z..0530Z`) contain only **unplayed 2026-12-29 PT** rows (`data/cbb/scoreboard_20261229.json`: 77 events, 0 completed); Dec 29 PT games start later today. Rounds 589/591 scored the Dec 28 NCAAB slices (523 canonical-YES tickers) and round 592 scored the Dec 28 NBA + NHL slice (1,156 tickers); all 1,679 are in the scored union. On 2026-12-29 07:26 PT `chalk_capture/data/settled.jsonl` gained 37 `26DEC28NYGDET` rows, covering 35 of the 48 Dec 28 NYG@DET NFL quote-log YES tickers. The **13 remaining residual YES tickers** (35 excluded by the union rule) are the only fresh never-scored settled real-Kalshi per-leg slice on disk. They are the alt-rung spread and total contracts served by the new `elo-glm-ml+alt_dist-v1` (11 spread) and `prior-scoring-total+alt_dist-v1` (2 total) models — the serve whose forward real-ask score rounds 540/551 flagged as the pending lead.
- `research/model_continuous/round_593/` had no earlier PREREG / REPORT / script work (only the harness PROMPT.md and counters).

## Hypothesis and strongest counterargument

The served NFL spread/total alt-rung model was replaced on Dec 26 10:38 AM PT by line-responsive `alt_dist-v1` models (round 540 audit); the old near-line-invariant `v2-games-frozen` serve lost to the Kalshi ask by +0.1745 Brier on Dec 24 (round 540). This round asks whether the frozen zero-refit shadow rules replicate and whether the **new `alt_dist-v1` NFL serve** beats the Kalshi ask on the first settled fresh real-ask slice that contains it.

**Lead counterargument (pre-registered):** this slice is **one PT date, one game, one game cluster, 13 residual legs**, exposed after settlement, and is the **non-`chalk_capture` complement** (all 11 spread tickers are DET-only ladders, both total tickers are over-side rungs at 37.5/40.5) — not a random sample. With **1 game cluster** (k=1 < 5), every game-cluster bootstrap CI and raw p in the frozen protocol is **undefined**, so every registered look is null by construction (Holm p = 1.000). The 80–99% FBQ-188 band has **n=1**. Every game settled before this PREREG, and the raw final score was visible during metadata checks. The new serve's `model_p` lies close to the ask on these ladders by construction (0.157–0.814 vs ask 0.18–0.85). Nothing here can be a general or tradable-edge claim: no held-out OOS, no prospective leg.

## Data (read-only; no writes outside this round folder and the look ledger)

1. `research/model_continuous/quote_time_log/log/manifest.jsonl` — 432 snapshot files with `rows_by_sport.NFL > 0`; the Dec 28 NYG@DET rows span `snap_20261228T1810Z..snap_20261229T0110Z` (15 snapshots × 96 NFL rows = 1,440 rows; 4,512 Dec-28 NFL rows scanned over all 432 files).
2. `research/forward_tracker/results.jsonl` — ends `26DEC27`, 0 `26DEC28` lines.
3. `research/strategy_lab/chalk_capture/data/settled.jsonl` — updated 2026-12-29 07:26 PT; 37 `26DEC28NYGDET` rows covering 35 of the 48 YES tickers (all 2 moneyline, 16 of 27 spread, 17 of 19 total).
4. `data/raw/nfl_games.csv` season 2026 row `2026_16_NYG_DET` (gameday `2026-12-28`, NYG 10 at DET 17, total 27) — settlement source.
5. Prior NFL legs for settlement-mapper validation only (NOT scored here): round 551 `legs_dec25_qtl_espn_residual.csv` (53 NFL), round 553 `legs_dec23_24_qtl_espn_residual.csv` (16 NFL), round 544 `legs_residual.csv` (16 NFL), round 540 `legs_dec24.csv` (32 NFL) = 117 prior settled NFL legs.

## Cohort construction (pre-registered; preflight counts)

From snapshots with `game_date_pt == 2026-12-28` and `sport == NFL`:
1. Keep rows with `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `model_p` non-missing, `side in {yes, no}`.
2. Take the **last** (latest `snapshot_ts_utc`) valid pre-tip quote row per `(ticker, side)`.
3. Exclude every ticker present in the prior scored union (forward_tracker/results.jsonl + chalk_capture settled.jsonl + prior round `legs*.csv`/`events*.csv` tickers; 83,667 tickers at preflight).
4. Keep **one canonical side per contract: `side == "yes"`**.
5. Settle each remaining YES ticker from `data/raw/nfl_games.csv` season 2026 final row for `(game_date_pt, event rest NYGDET)`; drop any push.

**Preflight (metadata only, before any outcome join):**
- 48 eligible canonical-YES tickers (1 game, 1 date); **35 in the scored union**, **13 unscored residual candidates**:
  - 11 `spread` (`KXNFLSPREAD-26DEC28NYGDET-DET5..DET21`, lines 4.5–20.5), model `elo-glm-ml+alt_dist-v1 (spread R0 residual-empirical, total Normal)`;
  - 2 `total` (`KXNFLTOTAL-26DEC28NYGDET-38`, `-41`, lines 37.5 and 40.5), model `prior-scoring-total+alt_dist-v1 (spread R0 residual-empirical, total Normal)`;
  - 0 moneyline; 0 in `forward_tracker/log.jsonl` for `26DEC28`; 13 not.
- `model_p` range 0.156795–0.813702; `ask` range 0.18–0.85; all 13 last rows at `2026-12-29T01:10:21Z` (`minutes_to_tip` 4.65; game start `2026-12-29T01:15:00Z`).
- Bands: `p<=0.50` 7, `0.50<p<=0.80` 5, `0.80<p<=0.90` 1, `p>0.90` 0, `0.80<=p<=0.99` **1**.
- Expected settled legs: ≤ 13 (preflight does not inspect leg outcomes; push/drop counted in extraction).

## Settlement rules (frozen)

- **NFL** (`data/raw/nfl_games.csv`, `season == 2026`): match `game_date_pt` from event `26DEC28` → `2026-12-28` and team-rest `NYGDET` against `away_team + home_team` (alias map `LAR→LA`, `WSH→WAS`, `JAX→JAC`, none needed here). Scores `{away: away_score, home: home_score}`.
- Ticker suffix parse: leading team code (e.g. `DET` from `DET10`) and numeric threshold.
- **moneyline:** `y = 1` iff team score > opponent score.
- **spread:** `line` = QTL line (half-integer); `margin = team score − opponent score`; `y = 1` iff `margin > line`; equal → `push` (dropped).
- **total:** `line` = QTL line; `tot = away + home`; `y = 1` iff `tot > line`; equal → `push` (dropped).
- **Mapper validation before scoring:** apply the identical rule to the 117 prior settled NFL legs (rounds 551/553/544/540, `matched == 1` and non-null `y`) against `data/raw/nfl_games.csv` 2026. Require exact `y` agreement (0 mismatches over all matched legs) to accept the mapper; any mismatch stops scoring and reports the discrepancy. Validation does not score new outcomes or change any registered look.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551/592)

Evaluate on this slice only (no refit, no parameter change):
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`): `fbq029_shadow_calibrate(model_p, sport="nfl", mode="joint")` (NFL Platt 0.90/−0.05).
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport="nfl", ask=ask)`.
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
- **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date/1 game; descriptive only).
- **FBQ-190** NBA same-player pairs — 0 NBA rows; **GH-010** NCAAB — 0 rows; **GH-008** and **FBQ-197** blocked (historical fit input `fs_nba_base.parquet` absent on disk; do not refit on this slice). Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (challenger − live `model_p` or model − ask as labelled; positive = worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee and continuous fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261303**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). As in rounds 550/551/589/591/592, a cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null).

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec28_qtl_nfl_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec28_qtl_nfl_yes_2026')` = **0**; planned 3 = 0 existing + 3 ≤ 3.

1. `fbq029_nfl_all_dBrier_vs_model` — all settled NFL legs, ΔBrier (FBQ-029 NFL shadow − live model).
2. `fbq188_pooled_p080_099_dBrier_vs_model` — `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model).
3. `nfl_altdist_v1_model_vs_ask_dBrier` — all settled NFL legs, ΔBrier (served `alt_dist-v1` model_p − Kalshi ask); positive = model worse than ask. This is the direct exposed score of the new NFL serve (rounds 540/551 lead).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `shadow_fixes_post_dec28_qtl_nfl_yes_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05 AND (descriptive) consistent sign across markets; otherwise **null**.
- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule / new-serve replication check on a new exposed slice; report stability vs rounds 540/544/550/551/592 side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring per CoS-108: the compact settled cohort CSV and `engine/shadow_fixes.py` go to Agent37; only light extraction/merge/verification runs locally.
