# Progress velocity — real outputs per lane

Generated: 2026-12-31 00:03 PT. Counts are real artifacts (reports, results, ledgers, captures), not heartbeats or logs. ZOMBIE_ALIVE = process running, work waiting, no real output for > 90 min.

| Lane | Status | Last 1h | Last 6h | Last 24h | Today | Last output (PT) | Min since | Alive | Waiting |
|---|---|---|---|---|---|---|---|---|---|
| claude_architect | IDLE_NO_RECENT_OUTPUT | 0 | 0 | 227 | 0 | 12-30 08:08 | 955.0 | True | 0 |
| freebuff_opencode | DEAD | 15 | 61 | 525 | 6 | 12-31 00:03 | 0.0 | False | 12 |
| llm_routine_dispatcher_reports | PRODUCING | 4 | 5 | 16 | 4 | 12-31 00:03 | 0.0 | None | 0 |
| daex_cloud | ZOMBIE_ALIVE | 0 | 0 | 114 | 0 | 12-30 16:24 | 458.8 | True | 3 |
| agent37 | ZOMBIE_ALIVE | 0 | 17 | 59 | 0 | 12-30 20:19 | 223.4 | True | 14 |
| ncaab_cbb | PRODUCING | 8 | 12 | 15 | 1 | 12-31 00:00 | 2.3 | True | 1 |
| alpha_scanner | PRODUCING | 6 | 8 | 9 | 2 | 12-31 00:03 | 0.1 | True | 1 |
| forward_tracker | IDLE_NO_RECENT_OUTPUT | 0 | 2 | 6 | 0 | 12-30 21:09 | 173.6 | None | 1 |

Claude completed jobs (queue.json): today 0, last 1h 0.

## Failover chain health
- Claude: available (completions last 30m: 0)
- Freebuff/OpenCode: available
- DAEX: available
- DeepSeek API fallback: ready
- Last failover pass: 2026-12-31T00:03:10-08:00; actions: ['deepseek_runner rc=0 ops/llm_routine_dispatcher/reports/deepseek_CLA-847.md"\n },\n {\n  "brief": "CLA-848.md",\n  "result": "report_written",\n  "report": "research/ops/llm_routine_dispatcher/reports/deepseek_CLA-848.md"\n }\n]']

Totals: 13 artifacts today, 33 in the last hour. Zombie lanes: daex_cloud, agent37.
Heal actions this pass: ['deepseek_runner rc=0 ops/llm_routine_dispatcher/reports/deepseek_CLA-845.md"\n },\n {\n  "brief": "CLA-846.md",\n  "result": "report_written",\n  "report": "research/ops/llm_routine_dispatcher/reports/deepseek_CLA-846.md"\n }\n]', 'deepseek_runner rc=0 ops/llm_routine_dispatcher/reports/deepseek_CLA-847.md"\n },\n {\n  "brief": "CLA-848.md",\n  "result": "report_written",\n  "report": "research/ops/llm_routine_dispatcher/reports/deepseek_CLA-848.md"\n }\n]']
