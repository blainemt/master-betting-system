# Firecrawl monitors (created Nov 24 2026 ~8:45 PM PT by the firecrawl_sources build)
No email/webhook: results are pulled into fc_signals.db by monitor_pull.py (run by run_loop.sh). Pause with `firecrawl monitor update <id> --state paused`.
| id | name | target | schedule (PT) | est credits/month |
|---|---|---|---|---|
| 01a210fe-6758-7630-8d98-b6ff8eed3063 | fc_sources NBA injury pages | scrape CBS NBA injuries + RotoWire NBA lineups, change tracking | every 20 min 9 AM–7 PM | ~4,320 |
| 01a210fe-789b-7652-86f5-e63b3ee1fe5c | fc_sources NBA injury-rest news | search monitor (3 queries, 1h window, AI change judge) | 9,11 AM,1,3,4,5,6 PM | see below |
