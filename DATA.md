# Data inventory for the GitHub mirror

This repo holds the code, docs, configs, bet ledgers, research reports, and small data files. Bulk data stays on the research box. The databases are published separately as compressed Git LFS snapshots under db_snapshots/ (see the README for restore steps).

## Database snapshots (Git LFS)

| Database | Raw size | Snapshot status |
|---|---|---|
| data/master.db | 19.9 GB | not in the first push; database snapshots are a later Git LFS step |
| data/snapshots.db | 10.6 GB | not in the first push; database snapshots are a later Git LFS step |
| data/pm.db | 2.7 GB | not in the first push; database snapshots are a later Git LFS step |
| research/offfeed_edges/data/offfeed.db | 1.3 GB | not in the first push; database snapshots are a later Git LFS step |
| data/master.db-wal | 1.2 GB | not in the first push; database snapshots are a later Git LFS step |
| data/game_lines.db | 1.1 GB | not in the first push; database snapshots are a later Git LFS step |
| data/edge_watch/news_watch.db | 1.0 GB | not in the first push; database snapshots are a later Git LFS step |
| data/snapshots.db-wal | 284.6 MB | not in the first push; database snapshots are a later Git LFS step |
| data/odds_hist.db | 217.9 MB | not in the first push; database snapshots are a later Git LFS step |
| data/live_snipe/shadow/wave16.sqlite3 | 103.9 MB | not in the first push; database snapshots are a later Git LFS step |
| research/line_movement/clv/cache/ladder.sqlite | 59.6 MB | not in the first push; database snapshots are a later Git LFS step |
| data/live_snipe/shadow/ledger.sqlite3 | 37.2 MB | not in the first push; database snapshots are a later Git LFS step |
| data/dabble_board.db | 35.1 MB | not in the first push; database snapshots are a later Git LFS step |
| data/nhl_goalie_pretip.sqlite3 | 26.4 MB | not in the first push; database snapshots are a later Git LFS step |
| data/odds_api_historical/checkpoint.sqlite | 12.4 MB | not in the first push; database snapshots are a later Git LFS step |
| data/lineups.db | 10.9 MB | not in the first push; database snapshots are a later Git LFS step |
| research/agent37_fleet/jobs/afl23_bundle/lineups_snapshot.sqlite | 10.7 MB | not in the first push; database snapshots are a later Git LFS step |
| data/predictions/p0_ledger.db | 10.6 MB | not in the first push; database snapshots are a later Git LFS step |
| research/line_movement/shadow_logger/shadow_quotes.db-wal.corrupt_2026-12-15 | 8.1 MB | not in the first push; database snapshots are a later Git LFS step |
| data/nhl_goalie_pretip.sqlite3-wal | 4.0 MB | not in the first push; database snapshots are a later Git LFS step |
| research/firecrawl_sources/fc_credits.db | 3.6 MB | not in the first push; database snapshots are a later Git LFS step |
| data/early_season_spreads.sqlite | 2.6 MB | not in the first push; database snapshots are a later Git LFS step |
| data/master.db-shm | 2.3 MB | not in the first push; database snapshots are a later Git LFS step |
| data/snapshots.db-shm | 576.0 KB | not in the first push; database snapshots are a later Git LFS step |
| data/_guardian_backfill/2026-12-23/finals_dec18/game_lines_dec18.db | 472.0 KB | not in the first push; database snapshots are a later Git LFS step |
| research/offfeed_edges/data/offfeed.db-journal | 96.7 KB | not in the first push; database snapshots are a later Git LFS step |
| data/x_news.db | 68.0 KB | not in the first push; database snapshots are a later Git LFS step |
| data/pm.db-shm | 32.0 KB | not in the first push; database snapshots are a later Git LFS step |
| data/master.db.bak-20261113-midloop-shm | 32.0 KB | not in the first push; database snapshots are a later Git LFS step |
| data/nhl_goalie_pretip.sqlite3-shm | 32.0 KB | not in the first push; database snapshots are a later Git LFS step |
| research/firecrawl_sources/fc_credits.db-shm | 32.0 KB | not in the first push; database snapshots are a later Git LFS step |
| research/line_movement/shadow_logger/shadow_quotes.db-shm | 32.0 KB | not in the first push; database snapshots are a later Git LFS step |
| research/issues_bot/events_seed/events_seed_2026-12-10.sqlite | 24.0 KB | not in the first push; database snapshots are a later Git LFS step |
| data/pm.db-wal | 0 B | not in the first push; database snapshots are a later Git LFS step |
| data/master.db.bak-20261113-midloop-wal | 0 B | not in the first push; database snapshots are a later Git LFS step |
| research/firecrawl_sources/fc_credits.db-wal | 0 B | not in the first push; database snapshots are a later Git LFS step |
| research/line_movement/shadow_logger/shadow_quotes.db-wal | 0 B | not in the first push; database snapshots are a later Git LFS step |
| research/strategy_lab/shadow_quotes.db | 0 B | not in the first push; database snapshots are a later Git LFS step |

## What was left out of the regular git tree

| Reason | Files | Size |
|---|---|---|
| database (see LFS snapshot list) | 38 | 38.6 GB |
| bulk data or per-run output | 124660 | 22.8 GB |
| over 50 MB | 32 | 2.7 GB |
| bulk raw data | 1 | 0 B |

Also left out: secret-like files (.env, keys, .secret), bank deposit and withdrawal records (research/risk/raw/deposits.json, research/risk/raw/withdrawals.json, research/risk/raw_live/deposits.json, research/risk/raw_live/withdrawals.json), caches, virtualenvs, vendored libraries, symlinks, and the protected files game_model.py and picks.py.

## Files over 50 MB

| File | Size |
|---|---|
| research/cbb_track_2026-11-30/shadow/quotes.jsonl | 229.2 MB |
| research/freebuff_runs/fbq465_work/f3_cache.pkl | 181.7 MB |
| research/forward_tracker/log.jsonl | 163.2 MB |
| models/v2/nhl/artifacts/v3/features.pkl | 131.0 MB |
| research/freebuff_runs/ext007_work/nhl_feat.parquet | 124.2 MB |
| research/freebuff_runs/gh030_work/eval_sets.parquet | 117.2 MB |
| research/discovery/sharp_traders/corpus/traders_raw.jsonl.gz | 111.5 MB |
| research/codex_manager/builds/2026-12-04_overconf_fwd/forward_captures.jsonl | 108.2 MB |
| data/nba_factors/player_features.pkl | 104.5 MB |
| research/agent37_fleet/jobs/afl23_bundle/player_features.pkl | 104.5 MB |
| data/leg_prob_sidecar.jsonl | 102.5 MB |
| research/runpod_gpu/batch16_build/batch16_payload.tgz | 85.3 MB |
| research/freebuff_runs/fbq530_work/raw/sbr_odds.json | 76.4 MB |
| data/nba_1q/artifacts/model.pkl | 73.8 MB |
| research/claude_architect/reports/CLA-708_scripts/shadow_v3_pools.jsonl | 72.7 MB |
| research/codex_manager/logs/nba_injury_scheduler.log | 69.5 MB |
| research/claude_architect/reports/CLA-258_scripts/out/kalshi_k_legs_2026.jsonl | 68.6 MB |
| research/runpod_gpu/batch03_out/batch03_stage_b_priced_grid.csv | 63.2 MB |
| research/claude_architect/reports/CLA-182_scripts/q.jsonl | 59.9 MB |
| research/runpod_gpu/batch08_build/batch08_data.tgz | 59.7 MB |
| research/claude_architect/reports/CLA-800_scripts/nfl_leg800.jsonl | 59.1 MB |
| research/freebuff_runs/ess001_cache/markets/KXNBAREB_settled.json | 57.9 MB |
| research/runpod_gpu/batch07/out/batch07_stage4_constructed_tickets.csv | 57.6 MB |
| research/claude_architect/reports/CLA-787_scripts/wf_events.jsonl | 56.9 MB |
| models/v2/cfb/panel.pkl | 56.8 MB |
| models/v2/nhl/artifacts/p0/features.pkl.gz | 56.7 MB |
| research/claude_architect/reports/CLA-747_scripts/W.jsonl | 55.1 MB |
| models/v2/nba/artifacts/v3/features.pkl | 55.1 MB |
| data/projection_cache/nhl_sog_predictions.pkl | 53.9 MB |
| data/projection_cache/nhl_points_predictions.pkl | 53.9 MB |
| research/freebuff_runs/ess001_cache/markets/KXNBAPTS_settled.json | 53.4 MB |
| research/freebuff_runs/ext007_work/nba_feat.parquet | 51.2 MB |

## Bulk data and per-run output by folder

| Folder | Files | Size |
|---|---|---|
| research/claude_architect | 4188 | 4.1 GB |
| data/cbb | 18558 | 2.6 GB |
| research/freebuff_runs | 8475 | 2.5 GB |
| research/agent37_fleet | 38906 | 2.3 GB |
| research/runpod_gpu | 425 | 1.6 GB |
| research/model_continuous | 3522 | 986.0 MB |
| data/predictions | 364 | 900.8 MB |
| data/nba_1q | 344 | 849.3 MB |
| data/projection_cache | 4123 | 559.2 MB |
| models/v2 | 187 | 509.9 MB |
| research/availability | 664 | 355.2 MB |
| research/strategy_lab | 766 | 351.3 MB |
| research/dabble_tracking | 279 | 338.5 MB |
| data/odds_api_historical | 24614 | 328.3 MB |
| research/codex_buckwild_2026-11-17 | 3587 | 306.2 MB |
| research/data_guardian | 63 | 292.5 MB |
| research/live_snipe | 945 | 259.0 MB |
| data/_guardian_backfill | 366 | 228.3 MB |
| research/live_game | 1069 | 193.5 MB |
| research/loop_runs | 213 | 162.0 MB |
| research/line_movement | 32 | 152.8 MB |
| research/matchup_features | 129 | 143.3 MB |
| data/iteration | 220 | 140.2 MB |
| research/cbb_track_2026-11-30 | 844 | 136.8 MB |
| research/codex_manager | 222 | 131.4 MB |
| data/lists | 104 | 106.1 MB |
| research/nba_specialist | 91 | 93.5 MB |
| research/daex_cloud | 47 | 80.2 MB |
| data/paper_trial_2026-11-06_to_2026-12-05 | 38 | 77.7 MB |
| research/nhl | 335 | 74.8 MB |
| research/backup_bot | 26 | 74.1 MB |
| research/loss_autopsy | 2455 | 66.8 MB |
| research/ideas | 34 | 65.5 MB |
| data/_guardian_injury_archive | 44 | 65.4 MB |
| research/ncaab | 284 | 60.3 MB |
| data/logs | 30 | 59.3 MB |
| research/self_loop | 104 | 52.7 MB |
| research/game_sim | 31 | 51.8 MB |
| research/model_researcher | 42 | 50.7 MB |
| research/prep | 90 | 48.1 MB |
| research/cal89 | 10 | 46.9 MB |
| research/context | 1503 | 44.4 MB |
| research/edge_breakthrough_dec16 | 31 | 43.8 MB |
| data/prewarm_pool | 121 | 43.4 MB |
| data/engine | 3 | 42.6 MB |
| research/codex_fix_newplayers_2026-11-02 | 15 | 42.4 MB |
| research/codex_scale_plan_2026-11-04 | 19 | 42.2 MB |
| research/codex_live_2026-11-03 | 7 | 36.3 MB |
| research/discovery | 77 | 35.4 MB |
| research/compute_lanes_gb175 | 50 | 33.1 MB |
| data/nba_factors | 5 | 32.5 MB |
| data/ops | 30 | 32.0 MB |
| research/bankroll_scaling | 4 | 31.7 MB |
| research/codex_allsports_2026-11-02 | 57 | 31.6 MB |
| research/leg_provenance | 36 | 31.2 MB |
| research/backtest05_prot_pairs | 9 | 31.2 MB |
| research/grok_work | 77 | 29.3 MB |
| research/issues_bot | 28 | 28.9 MB |
| research/catchup_recovery_2026_11_03 | 59 | 28.6 MB |
| data/live_snipe | 1 | 28.5 MB |
