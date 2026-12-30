# Progress velocity — real outputs per lane

Generated: 2026-12-30 01:58 PT. Counts are real artifacts (reports, results, ledgers, captures), not heartbeats or logs. ZOMBIE_ALIVE = process running, work waiting, no real output for > 90 min.

| Lane | Status | Last 1h | Last 6h | Last 24h | Today | Last output (PT) | Min since | Alive | Waiting |
|---|---|---|---|---|---|---|---|---|---|
| claude_architect | PRODUCING | 26 | 26 | 26 | 26 | 12-30 01:58 | 0.0 | True | 29 |
| freebuff_opencode | DEAD | 4 | 110 | 334 | 9 | 12-30 01:54 | 3.6 | False | 74 |
| llm_routine_dispatcher_reports | SLOW | 0 | 19 | 26 | 7 | 12-30 00:37 | 81.2 | None | 0 |
| daex_cloud | PRODUCING | 5 | 78 | 98 | 10 | 12-30 01:46 | 12.0 | True | 2 |
| agent37 | PRODUCING | 2 | 18 | 72 | 2 | 12-30 01:24 | 33.6 | True | 10 |
| ncaab_cbb | PRODUCING | 3 | 16 | 23 | 8 | 12-30 01:52 | 5.6 | True | 1 |
| alpha_scanner | PRODUCING | 5 | 6 | 8 | 5 | 12-30 01:30 | 28.1 | True | 1 |
| forward_tracker | IDLE_NO_RECENT_OUTPUT | 0 | 2 | 6 | 0 | 12-29 21:11 | 286.9 | None | 1 |

Claude completed jobs (queue.json): today 11, last 1h 11.

## Failover chain health
- Claude: available (completions last 30m: 5)
- Freebuff/OpenCode: available
- DAEX: available
- DeepSeek API fallback: ready
- Last failover pass: 2026-12-30T01:58:23-08:00; actions: ['deepseek_runner rc=0 [\n {\n  "brief": "CLA-829.md",\n  "result": "daily_cap_reached"\n }\n]']

Totals: 67 artifacts today, 45 in the last hour. Zombie lanes: none.
Heal actions this pass: ['deepseek_runner rc=0 [\n {\n  "brief": "CLA-829.md",\n  "result": "daily_cap_reached"\n }\n]', 'deepseek_runner rc=0 [\n {\n  "brief": "CLA-829.md",\n  "result": "daily_cap_reached"\n }\n]']
