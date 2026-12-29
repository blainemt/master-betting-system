# 00_FBQ-HIDDEN_SHARP_AND_TOOL_CRAWLER: Continuous Hidden-Sharp & Game-Changing Tool Discovery Engine

## Owner: Nadia (Intel, Data & Tool-Scout Manager)
## Goal
Extend `research/alpha_scanner/` with a continuous zero-Grok crawler (`hidden_sharp_crawler.py`) that hunts two ultra-high-signal targets across the open web, X/Twitter public search/mirrors, Reddit (`r/algobetting`, `r/sportsbook`), Substack, GitHub, and Kalshi/Polymarket sports-only leaderboards:

1. **Hidden / Low-Follower Real Sharps (Anti-Tout Filter):**
   - Actively seek quiet, low-follower accounts, bloggers, GitHub builders, and verifiable Kalshi/Polymarket sports traders (core 6 sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB — zero non-sports, zero promo/paid-tout accounts).
   - Score candidates by **substance over clout**: posts real CLV/calibration math, open code, market-microstructure insights, early injury/lineup/goalie mechanics, or verifiable timestamped winning patterns.
   - Reverse-engineer *how* each discovered sharp actually makes money (sport niche, timing window, alt-line vs. 1Q/1H, positive correlation, cash-out habits) into `research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md` and auto-convert their best structural methods into backtestable hypotheses for Devon + Marcus.

2. **Game-Changing Tools, APIs & Libraries (`research/sandbox_league/TOOL_SCOUT.md`):**
   - Continuously crawl GitHub, PyPI, HuggingFace, and quant blogs for newly released sports-data scrapers, play-by-play datasets, fast copula/Monte Carlo libraries, and free/cheap odds or injury feeds.
   - Split discoveries into: **(A) Free / Open-Source (wire immediately)** and **(B) Paid Upgrades (ranked strictly by ROI-per-dollar for once bankroll scales)**.

## Hard Safety Locks
- Zero Grok token burn; read-only research only; never touch protected DBs (`master.db`, `pm.db`, `snapshots.db`, `:8787`) or Dec 27+ holdout data.
