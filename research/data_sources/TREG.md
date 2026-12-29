# Treg (treg.to) — data-source audit for master-betting

Audited 2026-10-21, 11:10 AM PT. Read-only discovery through the `user-Treg` MCP (team "Grok", grok-16).
Balance before: $1.00 (free starter). Spent: about $0.0015 on 3 test calls. No team-owned tools are registered (`my_tools` is empty).

## Bottom line
Treg has **no sports data at all**. Catalog searches came back with verdict `none` ("gap") for:
"sports betting odds player props", "odds", "sports", "sportsbook", "NFL NBA NHL injury report",
"sports scores schedules player stats", "basketball football hockey game data", "live scores",
"historical weather past date hourly".
That means no odds of any kind (historical, live, opening, alternate, same-game parlay, line movement), no injury or lineup feeds,
no player tracking or advanced stats, no referee assignments, and no historical weather.
**It does nothing for (a) the historical real lines we lack.** The Odds API stays our only paid line source.

What it does have is generic web, social and news access. Of that, only X/Twitter reads, a page-change watcher and a
weather forecast are relevant, all for (b) news speed or context.

## Endpoints that are relevant (ranked)

| # | Endpoint id | What | Cost | Limits / notes |
|---|---|---|---|---|
| 1 | `anyapi.x.user.posts.timeline` (also `anyapi.x.user.posts`, routed `treg.x.user.posts`) | A handle's recent X posts (~20/page): text, `createdUtc` (epoch seconds), views/likes, cursor paging | $0.00075/call listed; actually charged $0.00045. The tweets+replies sibling is $0.0005 | Charged only on success. No published rate limit. Handle `ShamsCharania` returned 20 posts (newest Tue Oct 20, 8:50 AM PT; included the Simmons Achilles report from Sun Oct 18, 3:34 PM PT). Handle `Underdog__NBA` returned 0 rows, so the handle needs checking. **Unknown: how stale the scraper's copy is vs. live X.** Must be measured before relying on it. |
| 2 | `anyapi.x.search.posts` (routed `treg.x.search.posts`; `tikhub.x.twitter-web-fetch-search-timeline` $0.001) | X keyword search with advanced operators (`from:`, `since:`, `OR`), Latest/Top | $0.00075 listed; $0.0006 charged | p50 1.6 s, p95 2.7 s (Treg-observed); 68% hit rate. A `from:Underdog__NBA` test returned 0 rows. A tikhub review says "Latest" there isn't truly recency-sorted. |
| 3 | `x.x.search-posts-recent` / `x.x.search-posts-all` / `x.x.user.posts` | Official X API v2 via Treg's app (recent = 7 days; full archive) | $0.005 **per post returned** | `no_key_needed: false`. Official and timestamp-exact, but costs 7–10x more. The full-archive search could backfill **historical news timestamps** for news-lag studies (e.g. 1,000 posts ≈ $5). Not called. |
| 4 | `crawl4ai.watch.create` (+ `crawl4ai.watch.changes`, `crawl4ai.watch.budget.add`) | Hosted page monitor: a plain-English condition, checks as often as every 4 minutes, webhook/email on change | Creating a monitor is free. Checks cost 1 credit ($0.001), or 2 credits under 1 hour; a matched change costs 3 credits | A change reaches the feed about 1 minute after the check that finds it. A 4-minute cadence is **slower than our own recorder's 1-minute checks**, so there's no gain for pages we can already fetch. Needs a watch budget. Not called. |
| 5 | `crawl4ai.weather.forecast.daily` | Open-Meteo **daily** forecast, 1–16 days: max/min temp, precipitation, rain chance, max wind | $0.00015/call | Daily only, no hourly kickoff weather and no history. Open-Meteo itself is free and keyless, so calling it directly is better than paying Treg. |
| 6 | `valyu.markets.predictions.search` | Polymarket/Kalshi event search and prices | $0.005 per result ($0.05 for 10) | 17 lifetime samples, no example. Kalshi and Polymarket have free public APIs; use those directly if we want sports prediction-market prices as a sharp reference. Not called. |
| 7 | `treg.web.search.news` (`tinyfish.web.search.news` $0, `serper.google.serp.news` $0.001) | News search | $0–$0.007 | Aggregated news lags X and team feeds by minutes to hours. Low value for news speed. |
| — | `treg.reddit.subreddit.posts` ($0.001–0.002) | Subreddit feeds (e.g. r/sportsbook, r/nba) | | Sentiment only, unproven value. |

## Duplication with tools we already have
- A separate `user-X` MCP namespace (80 tools) is also connected to Blaine's session. If it's his own X developer
  account, it is **not metered by Treg** and should be preferred over rows 1–3. Check that before any X polling.
- Weather and prediction markets: free direct APIs exist (Open-Meteo, Kalshi, Polymarket).

## Recommendation
- (a) Historical real lines (game lines, alt lines, SGP, openers): **Treg has nothing.** Don't spend there.
- (b) Faster news: the only plausible use is polling beat-reporter and insider X accounts
  (Shams, team beat writers, Underdog NBA/NFL/NHL news accounts) at about $0.00045 per account per poll, and
  feeding the post's `createdUtc` into the news-speed tracker. Cost check: 20 accounts polled every minute for 4 hours
  ≈ 4,800 calls ≈ $2.20 a night. **The $1 free balance covers less than half of one such night.**
  Before building on it, run a small pre-registered latency test: compare `createdUtc` with the time Treg first
  returns the post. If the scraper lags by more than about 60 seconds, the edge is gone.
- `catalog_request` not filed (it's an external-facing action; ask first if wanted).
