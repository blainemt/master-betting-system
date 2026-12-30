# Fleet Health

Updated: 2026-12-30 02:03:42 PT | supervisor pid 1360774 | cycle 908 | every 120s | zero Grok tokens

RAM MemAvailable: 0.75 GiB (LOW < floor, non-critical spawns paused) | Disk /workspace: 90.6% used, 5.3 GiB free

Daemon counts: DEAD_BACKOFF=1, GREEN=30, STALLED=1
Drop-in registries: clean_db.json, gb175_paid_lane_refill.json

## Daemons

| Daemon | Status | PIDs | Heartbeat age (min) | Note |
|---|---|---|---|---|
| cbb_shadow_grade_supervisor | STALLED | 1317571 | 242.1 | flag only (restart_on_stall not enabled) |
| sharp_wallet_monitor | GREEN | 1318070 | 0.2 |  |
| alpha_scanner_loop | GREEN | 1318234 1681705 | 32.9 |  |
| hidden_sharp_crawler_loop | GREEN | 3312727 | 32.8 |  |
| forward_tracker_daily_grading | GREEN | 1340255 | 937.8 |  |
| llm_routine_dispatcher | GREEN | 1359377 | 0.0 |  |
| capture_game_lines_main | GREEN | 414185 | 3.0 |  |
| capture_game_lines_cbb | GREEN | 414184 | 4.6 |  |
| ncaab_capture_asks_loop | GREEN | 203801 | 10.3 |  |
| ncaab_forecast_loop | GREEN | 203803 | 92.1 |  |
| cbb_daily_collect_loop | GREEN | 2533437 | 15.8 |  |
| cfb_daily_collect_loop | GREEN | 3112788 | 212.9 |  |
| streamlit_tracker_loop | GREEN | 2352290 | 0.0 |  |
| live_game_ingame_capture | GREEN | 901955 901957 |  |  |
| kalshi_refresh_loop | GREEN | 1257212 1533149 |  |  |
| freebuff_nonstop_daemon | DEAD_BACKOFF |  | 4.7 | backoff 291s |
| opencode_daemon | GREEN | 2501878 | 4.7 |  |
| claude_architect_drain_loop | GREEN | 669964 1683202 | 0.0 |  |
| claude_zero_idle_watchdog | GREEN | 1519446 | 2.0 |  |
| daex_247_daemon | GREEN | 2460870 | 7.8 |  |
| agent37_247_daemon | GREEN | 646245 | 0.7 |  |
| model_continuous_supervisor | GREEN | 3168378 | 17.0 |  |
| nightly_dreamer_loop | GREEN | 710449 |  |  |
| blaine_clone_247 | GREEN | 764974 | 168.8 |  |
| ops_alert_watchdog | GREEN | 139122 |  |  |
| backup_ensure_running_loop | GREEN | 1285900 |  |  |
| nba_injury_scheduler | GREEN | 411785 |  |  |
| nhl_goalie_pretip | GREEN | 412053 |  |  |
| grader_scheduler | GREEN | 1283607 |  |  |
| clean_db_daily | GREEN | 2941856 | 0.5 |  |
| gb175_paid_lane_refill_watchdog | GREEN | 1413308 | 0.0 |  |
| discovered:scripts/kalshi_readonly_listener_supervisor.sh | GREEN | 1594922 |  |  |

## Compute queues

| Lane | Status | Depth | Floor | Busy | Idle min | Note |
|---|---|---|---|---|---|---|
| freebuff | OK | 74 | 5 | 5 | 0 |  |
| opencode | OK | 74 | 5 | 1 | 0 |  |
| claude_architect | OK | 22 | 5 | 7 | 0 |  |
| daex | LOW | 2 | 3 |  | 0 | lane self-replenishes | lanes=5 busy=5 errors_1h=12 drift=[] |
| agent37 | OK | 1 | 1 | 0 | 0 | daemon=idle |
| runpod | STANDBY | None | 1 | 2 | 0 | CoS-111: heavy compute routed to agent37 | latest artifact age 2 min | gb175 status=running procs=2 | feeders=['research/compute_lanes_gb175/lane_refill_watchdog.py (GB-175)'] |

## Actions this cycle

- none

## Recent auto-heals

- 2026-12-29 18:19:33 PT: opencode: queued 2 backlog prompts (.txt)
- 2026-12-29 18:46:14 PT: freebuff: queued 2 backlog prompts (.md)
- 2026-12-29 18:46:14 PT: opencode: queued 2 backlog prompts (.txt)
- 2026-12-29 18:56:49 PT: freebuff: queued 4 backlog prompts (.md)
- 2026-12-29 18:56:49 PT: opencode: queued 4 backlog prompts (.txt)
- 2026-12-29 19:42:57 PT: freebuff: queued 4 backlog prompts (.md)
- 2026-12-29 19:42:57 PT: opencode: queued 4 backlog prompts (.txt)
- 2026-12-29 20:11:16 PT: freebuff: queued 3 backlog prompts (.md)
- 2026-12-29 20:11:16 PT: opencode: queued 3 backlog prompts (.txt)
- 2026-12-30 00:50:41 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 00:52:42 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 01:05:44 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 01:14:01 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 01:31:58 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 01:52:11 PT: restart freebuff_nonstop_daemon: started

## Large files >500 MB (Backup Bot candidates; protected DBs excluded; nothing deleted)

- 821 MB 2026-12-15 20:29 /workspace/envs/hf_cache/hub/blobs/76/7625cc68ccb883993aa082127364cf33cc02ec1a527a46934879fd9ec256719a (stale >24h)
- 1440 MB 2026-12-30 01:34 /workspace/master-betting/data/game_lines.db
- 1153 MB 2026-12-29 20:57 /workspace/master-betting/data/edge_watch/news_watch.db
- 1437 MB 2026-12-30 01:34 /workspace/master-betting/research/offfeed_edges/data/offfeed.db
