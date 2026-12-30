# Progress velocity — real outputs per lane

Generated: 2026-12-29 23:03 PT. Counts are real artifacts (reports, results, ledgers, captures), not heartbeats or logs. ZOMBIE_ALIVE = process running, work waiting, no real output for > 90 min.

| Lane | Status | Last 1h | Last 6h | Last 24h | Today | Last output (PT) | Min since | Alive | Waiting |
|---|---|---|---|---|---|---|---|---|---|
| claude_architect | ZOMBIE_ALIVE | 0 | 0 | 0 | 0 | 12-28 12:20 | 2083.3 | True | 23 |
| freebuff_opencode | PRODUCING | 24 | 183 | 336 | 325 | 12-29 23:03 | 0.2 | True | 45 |
| llm_routine_dispatcher_reports | IDLE_NO_RECENT_OUTPUT | 0 | 12 | 19 | 19 | 12-29 21:01 | 122.8 | None | 0 |
| daex_cloud | PRODUCING | 29 | 68 | 88 | 88 | 12-29 22:59 | 4.4 | True | 4 |
| agent37 | SLOW | 0 | 32 | 70 | 70 | 12-29 21:34 | 88.9 | True | 10 |
| ncaab_cbb | PRODUCING | 8 | 16 | 23 | 22 | 12-29 22:57 | 6.1 | True | 1 |
| alpha_scanner | PRODUCING | 6 | 6 | 9 | 8 | 12-29 22:47 | 16.5 | True | 1 |
| forward_tracker | IDLE_NO_RECENT_OUTPUT | 0 | 2 | 6 | 6 | 12-29 21:11 | 112.4 | None | 1 |

Claude completed jobs (queue.json): today 0, last 1h 0.

## Failover chain health
- Claude: UNAVAILABLE backoff_active_no_completions_30m, rate_limited_35x_no_completions_30m, 8_items_rate_limited (completions last 30m: 0)
- Freebuff/OpenCode: available
- DAEX: available
- DeepSeek API fallback: ready
- Last failover pass: 2026-12-29T23:03:53-08:00; actions: ['deepseek_runner rc=0 [\n {\n  "brief": "CLA-GB200-01.md",\n  "result": "daily_cap_reached"\n }\n]']

Totals: 538 artifacts today, 67 in the last hour. Zombie lanes: claude_architect.
Heal actions this pass: ['deepseek_runner rc=0 [\n {\n  "brief": "CLA-GB200-01.md",\n  "result": "daily_cap_reached"\n }\n]', 'deepseek_runner rc=0 [\n {\n  "brief": "CLA-GB200-01.md",\n  "result": "daily_cap_reached"\n }\n]']
