# Agent37 Fleet Batch AFL-2 Spec — Right-Tail & 80–95%+ Calibration Sweeps

**Owner:** Right-Tail & Calibration Lead
**Executor:** Agent37 Fleet Lead (`a82d5eef-9595-4c51-a889-037a1199b956`)
**Trigger:** Queue right after AFL-1 completes (or run concurrently if Tier 2 RAM headroom permits inside the 200 GB concurrent cap / $75 budget).
**Scope:** Core 6 sports ONLY (`NBA`, `NFL`, `NHL`, `NCAAB` [shadow-only], `NCAAF`, `MLB`).
**Safety:** Use ONLY safe exported research files (`<= 100 MB` per shard via `AGENT37_INPUT_DIR` / `AGENT37_OUTPUT_DIR`). Never touch `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `checkpoint.sqlite`, or push to remote git.

## Why AFL-2 Does Not Duplicate AFL-1
- AFL-1 covers generic multi-sport floor/calibration sweeps, Kalshi combo-multiplier/RFQ haircuts, and Dabble v2.1 simulations.
- AFL-2 targets the exact unresolved alpha slices: `*PROT` YES floor vs NO ceiling 80–95%+ overconfidence, independent extreme tail-total NO boosters (with empty-net & line-relative features), and right-tail breakout / NO-ceiling veto sweeps.

## Sharding Plan (44 shards, 4–8 GB RAM each, `--parallel` up to 44)

### Track A — Shards 0–17: Calibration Shrinkage & Ask-Cap Sweeps (6 sports × 3 segments)
- Inputs: `research/freebuff_runs/fs_parlay_legs.parquet`, `fs_parlay_forward_legs.parquet`, `research/agent37_fleet/jobs/afl1_inputs/*.parquet` (MLB/NCAAF), `research/loss_autopsy/legs_all.jsonl`.
- Segments per sport: (1) `*PROT` / floor YES, (2) NO ceilings, (3) 0.80–0.85 / 0.85–0.90 / 0.90–0.95 / 0.95+ ask & model bands.
- Sweep: market-ask shrinkage weight `alpha` in `[0.0, 1.0]` step 0.05, Beta/Platt/isotonic temperature grids, ask caps, and minimum `model_p - ask` gates.
- Output: reliability tables + walk-forward OOS & 2026-27 forward holdout **game- and date-clustered t-stats**.

### Track B — Shards 18–31: Independent Extreme Tail-Total NO Booster Sweeps (14 shards)
- **NHL (shards 18–23):** `CLA-084_scripts/{feat,g_hist}.jsonl` + full `fs_nhl_dataset.parquet`. Sweep NO Over 9.5 and 10.5 filters on empty-net/pull-time risk, goalie workload, xG, refs, and ask ceilings (90¢–94¢). Check same-night bust dispersion (independence).
- **NBA / NCAAB-shadow (shards 24–27):** `CLA-085_scripts/{nba,ncaab}_wf_legs.jsonl`. Sweep line-relative offsets (`close + 25` to `close + 42`) and pace/blowout filters.
- **NFL / MLB (shards 28–31):** `CLA-086_scripts/{nfl,mlb}_wf_legs.jsonl`. Sweep line-relative rungs (NFL close-conditioned 55.5–65.5, MLB close-conditioned 11.5–14.5) and weather/pitcher/total-cap filters.

### Track C — Shards 32–43: Right-Tail Breakout & NO-Ceiling Veto Sweeps (12 shards)
- Inputs: sport-partitioned safe parquets (`fs_parlay_legs`, `fs_parlay_scored_*`, MLB/NCAAF `afl1_inputs`).
- Sweep prior-rate ladders + usage/pace/availability breakout flags (resolving missing feature columns cleanly without crashing like FBQ-828's `co_star_out_prev`) for:
  1. **YES extreme alt-line breakouts** (fewer legs, bigger multiplier)
  2. **NO-ceiling veto rules** (dropping NO legs where breakout risk makes actual hit rate trail ask by 3–8+ pts).

## Required Outputs & Promotion Gate
- Write per-shard `result.json` + aggregated summary to `research/agent37_fleet/outputs/afl2_right_tail_calibration/`.
- Enforce zero `gid` overlap across walk-forward folds, Benjamini-Hochberg / Bonferroni multiple-testing adjustment, and **forward OOS clustered t-stat >= 3.0** for promotion.
