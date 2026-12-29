# Firecrawl: what we have and what it costs (checked Nov 24 2026, ~8:30 PM PT)
Account: 100k-credit plan, billing period Nov 9 – Dec 9 2026; 73,313 credits left at 8:20 PM PT Nov 24 (26,687 used this period before this build).
Auth on the box: Firecrawl CLI v1.23.3 (`~/.local/bin/firecrawl`) with its stored key in `~/.config/firecrawl-cli/credentials.json` (never printed); our scripts read the same file (fc_common._key) and call REST v2. The Firecrawl MCP connector (user-Firecrawl, 34 tools) was signed in at ~8:30 PM PT and adds Alexandria data providers, interact, agent, monitors, crawl/map/parse.

| Feature | What it does | Cost | How we use it |
|---|---|---|---|
| search (web/news/images) | web or news results; `tbs` qdr:h/d/w or custom date range `cdr:1,cd_min:M/D/YYYY,cd_max:…`; optional scrape of results | 2 credits / 10 results (+1/page if scraped) | discovery for news, YouTube/podcast episodes, Reddit snippets; **cdr date ranges = backfill** |
| scrape | page → markdown/html/links/summary/json/changeTracking/screenshot | 1 credit/page | articles (exact `article:published_time`), **YouTube watch pages return the full transcript + tz-aware datePublished for 1 credit** |
| scrape json (LLM extraction w/ schema) | structured fields from a page | +4/page | tout picks (player, market, side, line) + injury/rotation notes from transcripts |
| query / highlights formats | LLM answer / passages about a page | +4/page | not used yet |
| audio / video formats | returns MP3/MP4 signed URL (YouTube etc.), not a transcript | +4/page | not needed: YouTube transcripts come free with scrape; no local whisper installed |
| checkPromptInjection | Firecrawl-side prompt-injection check | +4/page | not used; we run a free local regex detector → HIDDEN_INSTRUCTIONS.md |
| map | list a site's URLs | 1/call | available (e.g. map team sites / podcast archives) |
| crawl / batch scrape / `x download` | many pages | 1/page | available for archive backfills |
| monitor | scheduled page/crawl/search checks with diffs + AI change judge; first-seen timestamps | page target ~1/page/check; search target ≈ results scraped | 2 monitors (see MONITORS.md) |
| agent (spark-1-mini/pro) | autonomous multi-site extraction | dynamic; 5 free runs/day | not yet; candidate for hard-to-find archives |
| interact | live browser session on a scraped page | 2–7/browser-minute | for JS-only pages (e.g. date pickers) if needed |
| parse | local PDF/DOCX → markdown | 1/page (+1 per PDF page) | NBA official injury PDFs already handled by engine/injury_hist.py |
| X (x.com) URLs | Grok-backed X post/thread fetch | 30/request | too pricey for volume; X MCP is separate |
| Alexandria (MCP only) | typed data providers: youtube-com (search/channel_videos/video_transcript/video_details), particle podcasts (transcript search with since/until, speaker-labelled transcripts), Yahoo NBA player_news (publish times), nfl-com injuries/practice reports, espn-com injuries, sleeper trending adds/drops, startwho prop-consensus lines, polymarket | per-capability; discovery free | **Particle needs an org admin to accept its terms** (blocker, see README); others available to the agent via MCP |
| Unsupported | reddit.com scrape → HTTP 403 "we do not support this site" | – | Reddit enters only via search snippets |
Sources: docs.firecrawl.dev/billing, docs.firecrawl.dev/features/scrape, `firecrawl --help`, Alexandria catalog via MCP.
