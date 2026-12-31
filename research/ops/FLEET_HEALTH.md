# Fleet Health

Updated: 2026-12-31 00:09:10 PT | supervisor pid 228338 | cycle 1482 | every 120s | zero Grok tokens

RAM MemAvailable: 1.02 GiB (LOW < floor, non-critical spawns paused) | Disk /workspace: 83.1% used, 14.8 GiB free

Daemon counts: GREEN=36
Drop-in registries: clean_db.json, gb175_paid_lane_refill.json, gb218_cashout_thesis.json, gb221_auto_grader.json, gb226_telemetry.json, nightly_dec30_freebuff.json

## Daemons

| Daemon | Status | PIDs | Heartbeat age (min) | Note |
|---|---|---|---|---|
| cbb_shadow_grade_supervisor | GREEN | 1317571 | 129.1 |  |
| sharp_wallet_monitor | GREEN | 1318070 | 8.2 |  |
| alpha_scanner_loop | GREEN | 1318234 | 17.5 |  |
| hidden_sharp_crawler_loop | GREEN | 3312727 | 6.1 |  |
| forward_tracker_daily_grading | GREEN | 1340255 | 836.7 |  |
| llm_routine_dispatcher | GREEN | 1359377 | 2.2 |  |
| capture_game_lines_main | GREEN | 414185 | 0.7 |  |
| capture_game_lines_cbb | GREEN | 414184 | 5.4 |  |
| ncaab_capture_asks_loop | GREEN | 203801 | 8.3 |  |
| ncaab_forecast_loop | GREEN | 203803 | 25.0 |  |
| cbb_daily_collect_loop | GREEN | 2533437 | 93.2 |  |
| cfb_daily_collect_loop | GREEN | 3112788 | 46.7 |  |
| streamlit_tracker_loop | GREEN | 1098822 2352290 | 2.2 |  |
| live_game_ingame_capture | GREEN | 901955 901957 |  |  |
| kalshi_refresh_loop | GREEN | 959366 1090244 1257212 |  |  |
| freebuff_nonstop_daemon | GREEN | 1536581 | 4.7 |  |
| opencode_daemon | GREEN | 2501878 | 3.8 |  |
| claude_architect_drain_loop | GREEN | 669964 1099007 | 0.0 |  |
| claude_zero_idle_watchdog | GREEN | 1519446 | 2.4 |  |
| daex_247_daemon | GREEN | 1038035 | 3.0 |  |
| agent37_247_daemon | GREEN | 646245 | 2.4 |  |
| model_continuous_supervisor | GREEN | 3168378 | 7.9 |  |
| nightly_dreamer_loop | GREEN | 710449 |  |  |
| blaine_clone_247 | GREEN | 764974 | 19.4 |  |
| ops_alert_watchdog | GREEN | 139122 |  |  |
| backup_ensure_running_loop | GREEN | 1837480 |  |  |
| nba_injury_scheduler | GREEN | 411785 |  |  |
| nhl_goalie_pretip | GREEN | 412053 |  |  |
| grader_scheduler | GREEN | 1283607 |  |  |
| clean_db_daily | GREEN | 2941856 | 1.6 |  |
| gb175_paid_lane_refill_watchdog | GREEN | 1413308 | 4.3 |  |
| gb218_cashout_thesis_shadow | GREEN | 512747 | 2.0 |  |
| gb221_auto_grader | GREEN | 795273 795276 | 8.1 |  |
| gb226_telemetry_tracker | GREEN | 869408 | 15.7 |  |
| discovered:research/live_snipe/news_latency_shadow_supervisor.sh | GREEN | 1826895 |  |  |
| discovered:scripts/kalshi_readonly_listener_supervisor.sh | GREEN | 2797179 |  |  |

## Compute queues

| Lane | Status | Depth | Floor | Busy | Idle min | Note |
|---|---|---|---|---|---|---|
| freebuff | OK | 11 | 5 | 9 | 0 |  |
| opencode | OK | 10 | 5 | 2 | 0 |  |
| claude_architect | LOW | 0 | 5 | 0 | 446.8 | refill cooldown |
| daex | OK | 3 | 3 |  | 0 | lanes=5 busy=0 errors_1h=1 drift=[] |
| agent37 | OK | 2 | 1 | 6 | 0 | daemon=running |
| runpod | STANDBY | None | 1 | 2 | 0 | CoS-111: heavy compute routed to agent37 | latest artifact age 1 min | gb175 status=running procs=2 | feeders=['research/compute_lanes_gb175/lane_refill_watchdog.py (GB-175)'] |

## Actions this cycle

- none

## Recent auto-heals

- 2026-12-30 22:45:14 PT: claude_architect: ran replenisher python3 research/claude_architect/auto_replenish.py (rc=0 [2026-12-30 22:45:14 PT] CB-6 pause active (CLAUDE_CLI_PAUSE.json); not ref)
- 2026-12-30 22:51:36 PT: restart gb226_telemetry_tracker: started
- 2026-12-30 22:55:57 PT: claude_architect: ran replenisher python3 research/claude_architect/auto_replenish.py (rc=0 [2026-12-30 22:55:42 PT] CB-6 pause active (CLAUDE_CLI_PAUSE.json); not ref)
- 2026-12-30 22:58:00 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 23:06:11 PT: claude_architect: ran replenisher python3 research/claude_architect/auto_replenish.py (rc=0 [2026-12-30 23:06:11 PT] CB-6 pause active (CLAUDE_CLI_PAUSE.json); not ref)
- 2026-12-30 23:14:54 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 23:17:12 PT: claude_architect: ran replenisher python3 research/claude_architect/auto_replenish.py (rc=0 [2026-12-30 23:17:12 PT] CB-6 pause active (CLAUDE_CLI_PAUSE.json); not ref)
- 2026-12-30 23:19:19 PT: restart daex_247_daemon: started
- 2026-12-30 23:27:59 PT: claude_architect: ran replenisher python3 research/claude_architect/auto_replenish.py (rc=0 [2026-12-30 23:27:30 PT] CB-6 pause active (CLAUDE_CLI_PAUSE.json); not ref)
- 2026-12-30 23:30:02 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 23:38:31 PT: claude_architect: ran replenisher python3 research/claude_architect/auto_replenish.py (rc=0 [2026-12-30 23:38:31 PT] CB-6 pause active (CLAUDE_CLI_PAUSE.json); not ref)
- 2026-12-30 23:42:38 PT: restart freebuff_nonstop_daemon: started
- 2026-12-30 23:46:45 PT: restart daex_247_daemon: started
- 2026-12-30 23:48:48 PT: claude_architect: ran replenisher python3 research/claude_architect/auto_replenish.py (rc=0 [2026-12-30 23:48:48 PT] CB-6 pause active (CLAUDE_CLI_PAUSE.json); not ref)
- 2026-12-31 00:05:29 PT: claude_architect: ran replenisher python3 research/claude_architect/auto_replenish.py (rc=0 [2026-12-31 00:05:29 PT] CB-6 pause active (CLAUDE_CLI_PAUSE.json); not ref)

## Large files >500 MB (Backup Bot candidates; protected DBs excluded; nothing deleted)

- 821 MB 2026-12-15 20:29 /workspace/envs/hf_cache/hub/blobs/76/7625cc68ccb883993aa082127364cf33cc02ec1a527a46934879fd9ec256719a (stale >24h)
- 1618 MB 2026-12-30 23:58 /workspace/master-betting/data/game_lines.db
- 1618 MB 2026-12-30 23:58 /workspace/master-betting/data/game_lines.db.box-store-snap-dc8123c5cb4f9757
- 1184 MB 2026-12-30 20:58 /workspace/master-betting/data/edge_watch/news_watch.db
- 749 MB 2026-12-30 23:52 /workspace/master-betting/research/telemetry/telemetry.db
- 1484 MB 2026-12-30 23:58 /workspace/master-betting/research/offfeed_edges/data/offfeed.db
