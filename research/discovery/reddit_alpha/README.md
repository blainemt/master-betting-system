# Reddit Sports Analytics Alpha Harvester

Zero-Grok-token, resumable, wide-net crawler for sports analytics / quant betting / prediction-market Reddit threads.

Sources:
- PullPush archive (free; lags ~2 months; slow and rate-limits bursts).
- Firecrawl search CLI (`site:reddit.com ...`) for recent threads; returns title + snippet. Reddit pages themselves cannot be scraped by Firecrawl, and reddit.com .json returns 403 to direct Python.
- ScrapeCreators via Firecrawl Alexandria (agent MCP) for live listings and full comment threads; saved as raw/sc_*.json and ingested automatically.
- Firecrawl scrape for linked GitHub READMEs / blogs / papers (`--enrich-links N`).

Run:
- One pass: `python3 harvest_reddit_alpha.py --batch --comments 40 --enrich-links 15`
- Ingest newly dropped raw dumps and rebuild catalog: `python3 harvest_reddit_alpha.py --ingest-only`
- Detached continuous: `nohup ./run_reddit_alpha_continuous.sh --continuous &` (12h interval, lock-protected)

Outputs: posts.jsonl (scored threads), catalog.md (auto tables + catalog_notes.md curated section), links_index.json, state.json (cursors), raw/.
Freebuff jobs created from this harvest: FBQ-822, FBQ-823, FBQ-824.
