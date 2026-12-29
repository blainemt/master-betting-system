# 00_FBQ-247_ALPHA_INFO_SCANNER: Build 24/7 Zero-Grok Alpha Information Scanner

## Goal
Build a lightweight, standalone 24/7 Python scanner (`research/alpha_scanner/alpha_info_scanner.py`) that continuously discovers new sports-betting, quant, and prediction-market edge ideas across the web with ZERO Grok token burn and feeds high-signal discoveries into our non-Grok research loop (Claude + Freebuff + DAEX).

## Sources to Cover (all free / public / RSS / JSON endpoints first)
1. **Reddit (JSON/RSS feeds, no paid API needed):** `r/algobetting`, `r/sportsbook`, `r/Kalshi`, `r/Polymarket`, `r/nba`, `r/nfl`, `r/hockey`, `r/baseball` — filter for modeling, correlation, prop mispricing, injury/lineup mechanics, CLV, market microstructure, and sharp angles (core 6 sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB).
2. **arXiv & SSRN / Google Scholar RSS:** Quantitative sports modeling, player prop distributions, copulas/correlation, in-game win probability, calibration, and prediction-market microstructure.
3. **GitHub search / trending repos:** Open-source sports betting models, NBA/NFL/NHL/MLB simulators, play-by-play feature libraries, Kalshi/Polymarket quant tools.
4. **Scribd & public quant PDFs/docs:** Search public Scribd documents, slide decks, and betting research papers via DuckDuckGo/web search (`site:scribd.com` sports betting model / parlay correlation / player props / Kalshi) and extract titles + key summaries.
5. **Substacks, blogs & RSS feeds:** Sharp sports analytics Substacks, Pinnacle/BetBash/Unabated public articles, and X/Twitter public Nitter/RSS/web search mirrors where accessible without burning Grok tokens.

## Output & Filtering (Zero Noise)
- Deduplicate by URL/hash in a small local SQLite or JSONL ledger (`research/alpha_scanner/seen.jsonl`).
- Score each item for concrete, testable edge potential (reject generic picks, promos, and soccer/tennis/UFC).
- Append top findings to `research/alpha_scanner/ALPHA_DIGEST.md` and auto-generate concise hypothesis stubs in `research/alpha_scanner/candidates/` for Claude/Freebuff to audit and backtest.
- Keep RAM tiny (< 50 MB) and strictly follow all standing orders (never touch protected DBs `master.db`, `pm.db`, `snapshots.db`, `:8787`, or Dec 27+ holdout).

## Deliverables
1. Working `research/alpha_scanner/alpha_info_scanner.py` + dry-run test producing the first batch of real, deduplicated findings in `research/alpha_scanner/ALPHA_DIGEST.md`.
2. Safe cron/daemon launch instructions (or lightweight loop script) so it runs 24/7 with zero Grok usage.

## Open-Web Sniper Search & Query Expansion (Blaine EE Directive — Dec 27, 2026)
6. **General Open-Web Sniper Engine (Zero Grok Burn):**
   - Run rotating targeted open-web queries (via free web-search/RSS/Google News RSS/DuckDuckGo endpoints) across the entire internet — not just fixed subreddits.
   - Cover: sharp sports analytics blogs, university/quant sports-stats papers (`filetype:pdf`), YouTube quant/betting podcast transcripts, beat-writer & injury/lineup RSS feeds, referee/umpire/weather/travel mechanics, Kalshi/Polymarket/exchange microstructure writeups, and adjacent quant fields (options tail pricing, copulas, market-making, Bayesian updating).
7. **Automatic Sniper Follow-Up ("Rabbit-Hole" Expansion):**
   - Whenever a high-signal hit introduces a new author, dataset, formula, or edge concept (e.g., foul-trouble correlation, backup-goalie fatigue, 1Q pace-mismatch, closing-line microstructure), automatically queue 2–3 targeted follow-up searches for that author's other work, public code/datasets, and critiques.
8. **Sniper Ranking:**
   - Score every web hit on (a) novelty vs. our existing repo, (b) concrete testability on historical data, and (c) direct relevance to 85–95%+ parlay legs, positive-correlation stacks, and 1Q/1H markets. Keep only top-decile hits in `ALPHA_DIGEST.md` and auto-promote the best to `candidates/` for Devon + Maya.
