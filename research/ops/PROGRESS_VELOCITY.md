# Progress velocity — real outputs per lane

Generated: 2026-12-31 00:24 PT. Counts are real artifacts (reports, results, ledgers, captures), not heartbeats or logs. ZOMBIE_ALIVE = process running, work waiting, no real output for > 90 min.

| Lane | Status | Last 1h | Last 6h | Last 24h | Today | Last output (PT) | Min since | Alive | Waiting |
|---|---|---|---|---|---|---|---|---|---|
| claude_architect | IDLE_NO_RECENT_OUTPUT | 0 | 0 | 227 | 0 | 12-30 08:08 | 976.4 | True | 0 |
| freebuff_opencode | DEAD | 15 | 63 | 527 | 10 | 12-31 00:20 | 3.7 | False | 13 |
| llm_routine_dispatcher_reports | PRODUCING | 12 | 13 | 20 | 12 | 12-31 00:11 | 12.7 | None | 0 |
| daex_cloud | ZOMBIE_ALIVE | 0 | 0 | 111 | 0 | 12-30 16:24 | 480.3 | True | 6 |
| agent37 | ZOMBIE_ALIVE | 0 | 17 | 59 | 0 | 12-30 20:19 | 244.9 | True | 14 |
| ncaab_cbb | PRODUCING | 8 | 12 | 15 | 1 | 12-31 00:00 | 23.7 | True | 1 |
| alpha_scanner | PRODUCING | 5 | 8 | 9 | 4 | 12-31 00:23 | 1.5 | True | 1 |
| forward_tracker | IDLE_NO_RECENT_OUTPUT | 0 | 2 | 6 | 0 | 12-30 21:09 | 195.0 | None | 1 |

Claude completed jobs (queue.json): today 0, last 1h 0.

## Failover chain health
- Claude: available (completions last 30m: 0)
- Freebuff/OpenCode: available
- DAEX: available
- DeepSeek API fallback: ready
- Last failover pass: 2026-12-31T00:24:37-08:00; actions: ['deepseek_runner rc=0 [\n {\n  "brief": "CLA-855.md",\n  "result": "daily_cap_reached"\n }\n]']

Totals: 27 artifacts today, 40 in the last hour. Zombie lanes: daex_cloud, agent37.
Heal actions this pass: ['deepseek_runner rc=0 [\n {\n  "brief": "CLA-855.md",\n  "result": "daily_cap_reached"\n }\n]', 'deepseek_runner rc=0 [\n {\n  "brief": "CLA-855.md",\n  "result": "daily_cap_reached"\n }\n]']
