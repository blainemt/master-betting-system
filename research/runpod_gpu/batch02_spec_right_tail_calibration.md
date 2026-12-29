# GPU Batch 02 Spec — Right-Tail & 80–95%+ Calibration Engine

**Owner:** Right-Tail & Calibration Lead
**Executor:** Runpod GPU Lead (`7f07e8b8-86ee-47df-88fa-b6f7f01b7274`)
**Trigger:** Launch immediately after Batch 01 (`gb-betting-gpu-batch01`) completes and writes its report.
**Scope:** Core 6 sports ONLY (`NBA`, `NFL`, `NHL`, `NCAAB` [shadow-only], `NCAAF`, `MLB`). Never soccer, tennis, or UFC.
**Safety:** Read ONLY safe exported research parquets/JSONLs below. Never touch `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `checkpoint.sqlite`, or push to remote git.

## Why Batch 02 Does Not Duplicate Batch 01
- Batch 01 runs monthly expanding sweeps on `NBA/NFL/NHL/NCAAB` + 2M-trial copula MC, where `f_mean` is only populated for NBA and `MLB`/`NCAAF` + 2026-27 forward holdout legs are excluded.
- Real Kalshi `*PROT` legs hit **82.0% vs 88.0% ask** all-time (n=824), the **0.80–0.85 ask band** hits **79.6% vs 82.2% ask** (n=1,226), and `pick_log` **0.80–0.85 model band** hits **64.3% vs 82.1% predicted** (n=336). Historical NO ceilings at ask >= 0.80 hit **90.44% vs 92.16% ask** (n=248,173; NFL NO 73.76% vs 84.15%, NHL NO 86.76% vs 90.01%).

## Safe Input Datasets (No Protected DBs)
1. `research/freebuff_runs/fs_parlay_legs.parquet` (keeps `f_p_model` and `f_p_market`)
2. `research/freebuff_runs/fs_parlay_scored_{nfl,nhl,ncaab}.parquet` and `fs_parlay_part_nba_2023-24_scored.parquet`
3. `research/freebuff_runs/fs_parlay_forward_legs.parquet` (2026-27 held-out forward check, 59,814 rows)
4. `research/freebuff_runs/fs_nhl_dataset.parquet` (full file with empty-net, pull-time, and goalie-workload columns)
5. `research/agent37_fleet/jobs/afl1_inputs/*.parquet` (includes MLB 155,970 rows and NCAAF 11,938 rows)
6. `research/loss_autopsy/legs_all.jsonl` and `research/claude_handoff/real_ticket_legs_export.csv`
7. Booster extracts: `research/claude_architect/reports/CLA-084_scripts/{feat,g_hist}.jsonl`, `CLA-085_scripts/{nba,ncaab}_wf_legs.jsonl`, `CLA-086_scripts/{nfl,mlb}_wf_legs.jsonl`

## GPU Workstreams (A40 48 GB / RTX 4090, auto-terminate on completion)

### 1. Sport × Side Specific 80–95%+ Calibrators
- Backfill prior player `f_mean` for `NFL` and `NHL` (not just NBA) so `*PROT`-style YES floors are evaluated across all prop sports.
- Train separate calibrators by `(sport, side, segment)`:
  - Models: Beta calibration, hierarchical shrinkage toward market ask, temperature scaling, monotone isotonic, and GPU GBDT/quantile-NN residual calibrators.
  - Segments: `*PROT` YES floors, non-`*PROT` YES floors, NO ceilings, across bands `0.80–0.85`, `0.85–0.90`, `0.90–0.95`, `0.95+`.
- Evaluate on full multi-season walk-forward folds (zero `gid` overlap) + final held-out check on `fs_parlay_forward_legs.parquet` (2026-27).

### 2. Right-Tail Breakout & NO-Ceiling Veto Models
- Train GPU XGBoost / LightGBM / CatBoost + quantile neural net predicting right-tail smash probability for normal and extreme alt lines across NBA, NFL, NHL, MLB, NCAAB (shadow), NCAAF.
- Explicitly test the same right-tail score as a **NO-ceiling veto** (extending CLA-082 NBA 76.0% vs 84.3% model and CLA-083 NHL 76.3% vs 81.2% ask).

### 3. Extreme Tail-Total NO Booster Models
- NHL NO Over 9.5 / 10.5: train on full `fs_nhl_dataset.parquet` + `CLA-084_scripts/{feat,g_hist}.jsonl`, explicitly modeling **empty-net risk** (which caused 24.6% of NHL NO 9.5 busts) alongside goalie, xG, and ref features.
- Line-relative tail totals for NBA (`close + 30..40`), NFL (`close < 38` / line-relative rungs), and MLB (`total <= 7` / line-relative rungs).

### 4. Required Outputs & Promotion Bar
- Save summary JSON + Markdown report to `research/runpod_gpu/batch02_right_tail_calibration_report.{json,md}`.
- Every candidate must report: `n`, actual hit rate, mean predicted prob, mean ask, Brier/log-loss delta vs market ask, EV delta, and **game-clustered + date-clustered t-stats** on both walk-forward OOS and 2026-27 forward holdout.
- **Promotion Gate:** Forward OOS clustered **t-stat >= 3.0** after multiple-testing adjustment; anything below stays shadow/rejected.
