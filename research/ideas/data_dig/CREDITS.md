# Firecrawl credits for this data dig

Billing period (from `firecrawl_credit_usage`): 2026-11-10T00:42:46Z to 2026-12-10T00:42:46Z (Pacific: 2026-11-09 4:42 PM PT to 2026-12-09 4:42 PM PT).
Plan credits: 100,000. Team reserve for Blaine: leave 15k of the plan (85k bot cap). This run cap: **45k**.

| when | remainingCredits | notes |
|---|---:|---|
| start of dig (measured twice) | 51,724 | before the first `firecrawl_search` |
| after 4× `firecrawl_search` (tool-reported) | — | each search result reported `creditsUsed: 2` (8 total). Queries: free PBP sources; injury PDF archives; quant methods; (plus the first PBP search). No crawls, no agent runs, no scrapes in this job. |
| end of dig (re-checked after archive/recount) | 51,612 | drop of **112** from the start reading |

**Credits used on the shared team during this window: 112** (51,724 − 51,612). This job’s own tool results only attributed **8**. The credit-usage API cannot split the other 104 by job or MCP client; other agents on the same Firecrawl team may have used credits in parallel. Either way, **112 ≪ 45,000**, and remaining 51,612 is still above the 15k Blaine floor.

Almost all rows in `clean/` came from free APIs, official NBA PDFs, the official NHL API, and nflverse GitHub releases (CC BY 4.0) — not Firecrawl scrapes.
