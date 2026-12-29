# Progress velocity — real outputs per lane

Generated: 2026-12-28 19:40 PT. Counts are real artifacts (reports, results, ledgers, captures), not heartbeats or logs. ZOMBIE_ALIVE = process running, work waiting, no real output for > 90 min.

| Lane | Status | Last 1h | Last 6h | Last 24h | Today | Last output (PT) | Min since | Alive | Waiting |
|---|---|---|---|---|---|---|---|---|---|
| claude_architect | ZOMBIE_ALIVE | 0 | 0 | 920 | 646 | 12-28 12:20 | 439.7 | True | 23 |
| freebuff_opencode | PRODUCING | 17 | 67 | 150 | 127 | 12-28 19:38 | 1.3 | True | 9 |
| llm_routine_dispatcher_reports | IDLE_NO_RECENT_OUTPUT | 0 | 2 | 3 | 3 | 12-28 15:42 | 237.8 | None | 0 |
| daex_cloud | SLOW | 0 | 8 | 65 | 61 | 12-28 18:24 | 76.1 | True | 4 |
| agent37 | ZOMBIE_ALIVE | 0 | 12 | 36 | 36 | 12-28 16:24 | 195.8 | True | 3 |
| ncaab_cbb | PRODUCING | 13 | 15 | 27 | 25 | 12-28 19:19 | 20.9 | True | 1 |
| alpha_scanner | PRODUCING | 5 | 8 | 48 | 27 | 12-28 19:35 | 5.1 | True | 1 |
| forward_tracker | PRODUCING | 2 | 2 | 6 | 6 | 12-28 19:16 | 23.3 | None | 1 |

Claude completed jobs (queue.json): today 319, last 1h 0.

## Failover chain health
- Claude: UNAVAILABLE backoff_active_no_completions_30m, rate_limited_28x_no_completions_30m, 7_items_rate_limited, queue_pending_no_completion_45m (completions last 30m: 0)
- Freebuff/OpenCode: available
- DAEX: available
- DeepSeek API fallback: ready
- Last failover pass: 2026-12-28T19:40:17-08:00; actions: none

Totals: 931 artifacts today, 37 in the last hour. Zombie lanes: claude_architect, agent37.
Heal actions this pass: ['llm zombie flagged; failover found nothing reroutable']
