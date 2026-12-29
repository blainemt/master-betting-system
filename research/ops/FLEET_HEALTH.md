# Fleet Health

Updated: 2026-12-28 19:49:07 PT | supervisor pid 1423882 | cycle 287 | every 120s | zero Grok tokens

RAM MemAvailable: 4.57 GiB (ok) | Disk /workspace: 80.0% used, 18.6 GiB free

Daemon counts: GREEN=30
Drop-in registries: gb175_paid_lane_refill.json

## Daemons

| Daemon | Status | PIDs | Heartbeat age (min) | Note |
|---|---|---|---|---|
| cbb_shadow_grade_supervisor | GREEN | 1317571 | 46.7 |  |
| sharp_wallet_monitor | GREEN | 1318070 | 1.1 |  |
| alpha_scanner_loop | GREEN | 1318234 2742124 | 30.4 |  |
| hidden_sharp_crawler_loop | GREEN | 1318236 | 14.0 |  |
| forward_tracker_daily_grading | GREEN | 1340255 | 729.4 |  |
| llm_routine_dispatcher | GREEN | 1359377 | 1.0 |  |
| capture_game_lines_main | GREEN | 414185 | 1.4 |  |
| capture_game_lines_cbb | GREEN | 414184 | 1.7 |  |
| ncaab_capture_asks_loop | GREEN | 203801 | 1.7 |  |
| ncaab_forecast_loop | GREEN | 203803 | 29.8 |  |
| cbb_daily_collect_loop | GREEN | 2533437 | 48.6 |  |
| cfb_daily_collect_loop | GREEN | 3112788 | 232.9 |  |
| streamlit_tracker_loop | GREEN | 2352290 2741603 | 0.6 |  |
| live_game_ingame_capture | GREEN | 901955 901957 |  |  |
| kalshi_refresh_loop | GREEN | 1257212 |  |  |
| freebuff_nonstop_daemon | GREEN | 1987014 | 0.6 |  |
| opencode_daemon | GREEN | 2501878 | 0.5 |  |
| claude_architect_drain_loop | GREEN | 669964 | 0.3 |  |
| claude_zero_idle_watchdog | GREEN | 1519446 | 1.0 |  |
| daex_247_daemon | GREEN | 2460870 | 0.2 |  |
| agent37_247_daemon | GREEN | 646245 | 0.2 |  |
| model_continuous_supervisor | GREEN | 3168378 | 14.4 |  |
| nightly_dreamer_loop | GREEN | 710449 |  |  |
| blaine_clone_247 | GREEN | 764974 | 90.5 |  |
| ops_alert_watchdog | GREEN | 139122 |  |  |
| backup_ensure_running_loop | GREEN | 1988503 |  |  |
| nba_injury_scheduler | GREEN | 411785 |  |  |
| nhl_goalie_pretip | GREEN | 412053 |  |  |
| grader_scheduler | GREEN | 1283607 |  |  |
| gb175_paid_lane_refill_watchdog | GREEN | 1413308 | 2.0 |  |

## Compute queues

| Lane | Status | Depth | Floor | Busy | Idle min | Note |
|---|---|---|---|---|---|---|
| freebuff | OK | 7 | 5 | 15 | 0 |  |
| opencode | OK | 6 | 5 | 2 | 0 |  |
| claude_architect | OK | 23 | 5 | 0 | 0 |  |
| daex | LOW | 2 | 3 |  | 0 | lane self-replenishes | lanes=5 busy=3 errors_1h=6 drift=[] |
| agent37 | LOW | 0 | 1 | 2 | 0 | refill cooldown | daemon=running |
| runpod | MONITOR | None | 1 | 1 | 0 | latest artifact age 1861 min | gb175 status=running procs=1 | feeders=['research/compute_lanes_gb175/lane_refill_watchdog.py (GB-175)'] |

## Actions this cycle

- none

## Recent auto-heals

- 2026-12-28 08:09:48 PT: freebuff: queued 6 backlog prompts (.md)
- 2026-12-28 08:09:48 PT: opencode: queued 6 backlog prompts (.txt)
- 2026-12-28 17:33:09 PT: freebuff: queued 6 backlog prompts (.md)
- 2026-12-28 17:33:09 PT: opencode: queued 6 backlog prompts (.txt)
- 2026-12-28 18:12:10 PT: freebuff: queued 2 backlog prompts (.md)
- 2026-12-28 18:12:10 PT: opencode: queued 2 backlog prompts (.txt)
- 2026-12-28 18:41:59 PT: freebuff: queued 2 backlog prompts (.md)
- 2026-12-28 18:41:59 PT: opencode: queued 2 backlog prompts (.txt)
- 2026-12-28 19:01:56 PT: freebuff: queued 2 backlog prompts (.md)
- 2026-12-28 19:01:56 PT: opencode: queued 2 backlog prompts (.txt)
- 2026-12-28 19:35:46 PT: freebuff: queued 3 backlog prompts (.md)
- 2026-12-28 19:35:46 PT: opencode: queued 3 backlog prompts (.txt)

## Large files >500 MB (Backup Bot candidates; protected DBs excluded; nothing deleted)

- 821 MB 2026-12-15 20:29 /workspace/envs/hf_cache/hub/blobs/76/7625cc68ccb883993aa082127364cf33cc02ec1a527a46934879fd9ec256719a (stale >24h)
- 1227 MB 2026-12-28 19:33 /workspace/master-betting/data/game_lines.db
- 1098 MB 2026-12-28 19:33 /workspace/master-betting/data/edge_watch/news_watch.db
- 1379 MB 2026-12-28 19:33 /workspace/master-betting/research/offfeed_edges/data/offfeed.db
