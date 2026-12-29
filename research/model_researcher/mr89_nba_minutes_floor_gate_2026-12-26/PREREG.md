# PREREG — MR-89 NBA rolling minutes-floor / starter-bench gate and pick_log 0.80–0.85 overconfidence

**Locked:** 2026-12-26 (America/Los_Angeles), BEFORE any gate/shrinkage was scored on outcomes.
**Owner:** Model Researcher. Paper/research only. 0 live wiring unless every promotion criterion below passes.

## 0. Disclosure of what was already inspected (honesty)
Before this prereg was written, a DESCRIPTIVE audit of `pick_log` (`data/master.db`, `?mode=ro`) was run to verify the headline numbers and break them down by league, venue, page, market, side, cal_p vs model_prob, duplication, and rolling L5 minutes/role. That audit looked at outcomes by subgroup. It found (see REPORT) that the 7d 0.80–0.85 band is 100% NBA unders and is concentrated in Dabble rows whose `fair_prob` is ~0.55, and that row duplication inflates the gap. Because of that exposure, the `pick_log` evaluation below is treated as **exposed / diagnostic**, not clean OOS. The F3 Kalshi gate scoring had NOT been run at lock time. Previously published overnight numbers (proj_minutes <= 18 NBA YES >= 75c: hit 75.68% vs ask 84.26%, n=74) were known.

## 1. Datasets
- **P — pick_log**: `data/master.db` `pick_log`, read-only. Graded rows `result in {win, loss}` with `p = COALESCE(cal_p, model_prob)`. Game date = `start_utc` in America/Los_Angeles (matches the 2026-12-26 calibration report). Windows: 7d = Dec 19–25, 30d = Nov 26–Dec 25. Reported both row-weighted (as published) and deduplicated by `leg_key` (last `shown_at`).
- **F3 — real Kalshi**: `research/model_continuous/quote_time_log/log/snap_*.parquet` joined to settled outcomes from `research/forward_tracker/results.jsonl` + `research/strategy_lab/pools/results_public_cache.jsonl` via `score_quote_log`. Pregame, minutes_to_tip within score_quote_log bounds, nearest to 30 min, valid ask, one row per (ticker, side). NBA props only (`series` startswith KXNBA and market_type startswith prop). `slate_date_et` = `game_start_utc` converted to America/New_York. No `fs_parlay_legs.parquet` / `translated_main_fair` rows are used (CoS-064 guardrail 1).
- **Minutes**: NBA box scores `data/raw/nba_v2/box` + `data/raw/nba_box`, `slate_date` = game UTC converted to America/New_York. Only games with ET slate_date strictly before the leg's ET slate date and DNP/0-minute rows excluded.
- **Context only**: `research/loss_autopsy/legs_causal_tags.jsonl` (Dec 25 only; not used for scoring).

## 2. Candidate rules (parameter-frozen)
Rolling window = player's last 5 prior appearances (>= 3 required; if < 3 prior appearances the leg is NOT flagged, fail-open on missing history, and the count of such legs is reported).
- **R1 L5MIN18**: flag if min(L5 minutes) < 18.
- **R2 L5P10_18**: flag if 10th percentile of L5 minutes <= 18.
- **R3 BENCH**: flag if share of L5 appearances started < 0.5.
- **R4 PROJ18**: flag if quote-time `proj_minutes` <= 18.
- **R5 PROJ18_YES**: R4 applied to YES side only.
- **S1 SHRINK50**: for legs flagged by R4, p_new = ask + 0.5*(model_p - ask) (shrink toward Kalshi ask). Calibration-only.
- **S2 BENCH_SHRINK50**: for legs flagged by R3, p_new = ask + 0.5*(model_p - ask).
Hard gate action = exclude flagged legs. Shrinkage action = change probability only.

## 3. Splits
- F3 development: ET slate_date < 2026-12-19. F3 holdout (primary OOS): ET slate_date 2026-12-19..2026-12-25. Full-sample numbers are reported as secondary.
- pick_log: 7d and 30d windows as published (exposed, diagnostic).

## 4. Metrics
- Calibration: Brier and log-loss of served `model_p` vs outcome; for gates, Brier/LL of retained legs vs the same legs before gating is NOT comparable across different leg sets, so gates are judged on hit − ask and ROI within equal ask bands; shrinkage is judged on Brier/LL delta vs served model_p on the same legs.
- Equal-ask bands by the side's Kalshi ask: [0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,1.00), plus pooled ask >= 0.80. YES and NO reported separately and pooled.
- hit − ask (pp) for ungated, retained, and flagged subsets.
- Net taker ROI per $1 contract: payoff = y − ask − fee; fee_ceil = ceil(7*ask*(1−ask))/100, fee_cont = 0.07*ask*(1−ask). Also the flagged subset's own ROI (a gate is only useful if the legs it removes lose money after fees).
- Bootstrap: B = 2000, clustered by game_key (primary) and by slate_date_et (secondary), seed 42, percentile 95% CI.

## 5. Promotion criteria (ALL required; otherwise KILL or HOLD)
A hard gate is promotable only if, on the F3 holdout AND on the full F3 sample:
1. Flagged subset (NBA props, ask >= 0.80) has hit − ask <= −3.0 pp and its game-clustered 95% CI upper bound < 0.
2. Flagged subset net taker ROI (ceil fee) < 0 with game-clustered CI upper bound < 0.
3. Within EVERY equal-ask band [0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,1) with >= 20 retained legs, retained hit − ask is not worse than ungated hit − ask by more than 1.0 pp.
4. Retained pooled (ask >= 0.80) net taker ROI (ceil) improves vs ungated, and the game-clustered CI of the improvement excludes 0.
5. Healthy legs: among non-flagged starter legs (L5 start share >= 0.6) with ask >= 0.80, nothing changes; and the gate removes <= 35% of ask >= 0.80 legs.
6. Holdout flagged subset has >= 30 legs and >= 8 games; otherwise INCONCLUSIVE (no promotion).
A shrinkage rule is promotable only if Brier and log-loss both improve vs served model_p on holdout legs with model_p >= 0.80, with game-clustered CI of dBrier upper bound < 0, and it does not worsen Brier on non-flagged legs.
Additionally, a minutes gate is NOT credited with fixing pick_log 0.80–0.85 unless removing/shrinking flagged pick_log rows reduces the absolute 0.80–0.85 calibration gap by at least half on both 7d and 30d, row-weighted and deduplicated.

## 6. Driver diagnosis (pick_log)
Report the share of the 0.80–0.85 and 0.85–0.90 calibration gap attributable to venue (Dabble / Underdog / Kalshi), duplication, market/stat, side, and minutes/role. If the primary driver is not minutes, state it and test the relevant alternative descriptively (no promotion of an untested alternative).
