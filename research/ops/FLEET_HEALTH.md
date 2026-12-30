# Fleet Health

Updated: 2026-12-29 23:02:58 PT | supervisor pid 1423882 | cycle 840 | every 120s | zero Grok tokens

RAM MemAvailable: 3.89 GiB (ok) | Disk /workspace: 82.1% used, 16.0 GiB free

Daemon counts: GREEN=31
Drop-in registries: clean_db.json, gb175_paid_lane_refill.json

## Daemons

| Daemon | Status | PIDs | Heartbeat age (min) | Note |
|---|---|---|---|---|
| cbb_shadow_grade_supervisor | GREEN | 1317571 | 62.0 |  |
| sharp_wallet_monitor | GREEN | 1318070 | 1.6 |  |
| alpha_scanner_loop | GREEN | 1318234 | 19.1 |  |
| hidden_sharp_crawler_loop | GREEN | 3312727 | 15.6 |  |
| forward_tracker_daily_grading | GREEN | 1340255 | 757.8 |  |
| llm_routine_dispatcher | GREEN | 1359377 | 0.8 |  |
| capture_game_lines_main | GREEN | 414185 | 0.0 |  |
| capture_game_lines_cbb | GREEN | 414184 | 4.5 |  |
| ncaab_capture_asks_loop | GREEN | 203801 | 19.3 |  |
| ncaab_forecast_loop | GREEN | 203803 | 38.4 |  |
| cbb_daily_collect_loop | GREEN | 2533437 | 83.0 |  |
| cfb_daily_collect_loop | GREEN | 3112788 | 32.8 |  |
| streamlit_tracker_loop | GREEN | 2352290 | 0.4 |  |
| live_game_ingame_capture | GREEN | 901955 901957 |  |  |
| kalshi_refresh_loop | GREEN | 1165390 1177002 1257212 |  |  |
| freebuff_nonstop_daemon | GREEN | 1987014 | 1.8 |  |
| opencode_daemon | GREEN | 2501878 | 1.7 |  |
| claude_architect_drain_loop | GREEN | 669964 | 0.2 |  |
| claude_zero_idle_watchdog | GREEN | 1519446 | 0.8 |  |
| daex_247_daemon | GREEN | 2460870 | 0.4 |  |
| agent37_247_daemon | GREEN | 646245 | 0.1 |  |
| model_continuous_supervisor | GREEN | 3168378 | 26.4 |  |
| nightly_dreamer_loop | GREEN | 710449 |  |  |
| blaine_clone_247 | GREEN | 764974 | 198.7 |  |
| ops_alert_watchdog | GREEN | 139122 |  |  |
| backup_ensure_running_loop | GREEN | 1988503 |  |  |
| nba_injury_scheduler | GREEN | 411785 |  |  |
| nhl_goalie_pretip | GREEN | 412053 |  |  |
| grader_scheduler | GREEN | 1283607 |  |  |
| clean_db_daily | GREEN | 2941856 | 0.8 |  |
| gb175_paid_lane_refill_watchdog | GREEN | 1413308 | 2.0 |  |

## Compute queues

| Lane | Status | Depth | Floor | Busy | Idle min | Note |
|---|---|---|---|---|---|---|
| freebuff | OK | 45 | 5 | 11 | 0 |  |
| opencode | OK | 45 | 5 | 2 | 0 |  |
| claude_architect | OK | 23 | 5 | 0 | 0 |  |
| daex | OK | 4 | 3 |  | 0 | lanes=5 busy=5 errors_1h=5 drift=[] |
| agent37 | OK | 1 | 1 | 2 | 0 | daemon=running |
| runpod | MONITOR | None | 1 | 2 | 0 | latest artifact age 154 min | gb175 status=running procs=2 | feeders=['research/compute_lanes_gb175/lane_refill_watchdog.py (GB-175)'] |

## Actions this cycle

- none

## Recent auto-heals

- 2026-12-29 17:35:28 PT: opencode: queued 3 backlog prompts (.txt)
- 2026-12-29 17:49:18 PT: freebuff: queued 3 backlog prompts (.md)
- 2026-12-29 17:49:18 PT: opencode: queued 3 backlog prompts (.txt)
- 2026-12-29 18:03:19 PT: freebuff: queued 2 backlog prompts (.md)
- 2026-12-29 18:03:19 PT: opencode: queued 2 backlog prompts (.txt)
- 2026-12-29 18:19:33 PT: freebuff: queued 2 backlog prompts (.md)
- 2026-12-29 18:19:33 PT: opencode: queued 2 backlog prompts (.txt)
- 2026-12-29 18:46:14 PT: freebuff: queued 2 backlog prompts (.md)
- 2026-12-29 18:46:14 PT: opencode: queued 2 backlog prompts (.txt)
- 2026-12-29 18:56:49 PT: freebuff: queued 4 backlog prompts (.md)
- 2026-12-29 18:56:49 PT: opencode: queued 4 backlog prompts (.txt)
- 2026-12-29 19:42:57 PT: freebuff: queued 4 backlog prompts (.md)
- 2026-12-29 19:42:57 PT: opencode: queued 4 backlog prompts (.txt)
- 2026-12-29 20:11:16 PT: freebuff: queued 3 backlog prompts (.md)
- 2026-12-29 20:11:16 PT: opencode: queued 3 backlog prompts (.txt)

## Large files >500 MB (Backup Bot candidates; protected DBs excluded; nothing deleted)

- 821 MB 2026-12-15 20:29 /workspace/envs/hf_cache/hub/blobs/76/7625cc68ccb883993aa082127364cf33cc02ec1a527a46934879fd9ec256719a (stale >24h)
- 1423 MB 2026-12-29 22:40 /workspace/master-betting/data/game_lines.db
- 1153 MB 2026-12-29 20:57 /workspace/master-betting/data/edge_watch/news_watch.db
- 1434 MB 2026-12-29 22:40 /workspace/master-betting/research/offfeed_edges/data/offfeed.db
