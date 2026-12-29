# 00_FBQ-HIDDEN_SHARP_AND_TOOL_CRAWLER - Study Summary

**Owner:** Nadia (Intel, Data & Tool-Scout) - read-only research, zero Grok/LLM tokens.
**Date:** 2026-12-27 (7 crawl cycles completed)

## Deliverables (explicit study paths)

- `research/alpha_scanner/hidden_sharp_crawler.py` - continuous stdlib-only zero-Grok crawler
  (`--once`, `--dry-run`, `--daemon`, `--max-jobs`, `--max-followups`; fcntl lock; low RAM).
- `research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md` - ranked hidden-sharp candidates (substance over clout),
  anti-tout filter, reverse-engineered structural methods, backtestable hypotheses, source health.
- `research/alpha_scanner/hidden_sharp_candidates/` - 11 backtestable hypothesis stubs + `index.jsonl`
  assigned to Devon (Alpha & Simulation) + Marcus (Sandbox League), all PENDING AUDIT.
- `research/alpha_scanner/run_hidden_sharp_loop.sh` + `HIDDEN_SHARP_README.md` - 24/7 launch and ops notes.
- `research/sandbox_league/TOOL_SCOUT.md` - (A) free/open-source tools to wire immediately,
  (B) The Odds API paid tiers ranked by ROI-per-dollar (20K $30/mo index 3.0 first; 100K $59 1.61;
  5M $119 0.82; 15M $249 0.40), (C) watchlist, source health.
- `research/sandbox_league/tool_scout_wiring_queue.json` - top 12 free tools for owner-approved wiring.
- Runtime state/dedupe/log: `research/alpha_scanner/hidden_sharp_state.json`,
  `hidden_sharp_seen.jsonl`, `hidden_sharp_crawler.log`, `.hidden_sharp.lock` (created when running).

## What the crawl found

- **Hidden sharps:** 14 candidates tracked, 11 cleared the playbook report floor (4.2/10) across
  NFL/MLB/NBA; 11 hypothesis stubs written. Examples: quiet GitHub builders with walk-forward NFL/MLB
  models (0-1 star repos), r/algobetting posters with public CLV/ledger/calibration posts.
  Clout proxy low for all reported candidates; no follower counts fabricated.
- **Anti-tout filter:** rejects promo/paid-pick/VIP/Discord/DFS patterns, mainstream clout outlets,
  off-sport (soccer/tennis/UFC/KBO/greyhound/etc.), game previews, regulation news and recruiting posts.
- **Tools:** 151 tools tracked from GitHub (102), HuggingFace datasets (14), PyPI (12), Google News
  tools/blogs (11), live-probed free feeds (7), HF models (3), Kalshi/Polymarket feeds (2).
  Free list includes sportsdataverse, sportsipy, nba_api, pybaseball, Hockey-Scraper, pymlb_statsapi,
  pyvinecopulib/torchvinecopulib, pykalshi, polymarket-apis, Kalshi/Polymarket feeds and live probes.
- **Source health:** Google News, GitHub, PyPI JSON, HuggingFace, arXiv, HN, PullPush (intermittent),
  Kalshi series, Polymarket Gamma work. Reddit direct 403, X nitter mirrors blocked, Kalshi/Polymarket
  leaderboard endpoints 404/410, DraftKings probe 403 - all health-logged.

## Safety / validation guardrails

No protected DBs opened (`master.db`, `odds_hist.db`, `pm.db`, `snapshots.db`), no WAL/SHM, no recorders,
no `:8787`, no live models/processes, no Dec 27+ holdout data, no bets/trading APIs, no git commit/push.
No raw prediction dumps created (compact JSON + markdown only). No git-tracked report overwritten.
Every hypothesis stub carries the mandatory real-vig/real-ask gate, ET slate-date F3 coverage rule and
`maker_fill_simulator.py` adverse-selection guardrail for maker-priced claims.

## Not verified / not done

- No candidate or tool was backtested or wired into live models; playbook and tool scout are
  discovery + PENDING AUDIT artifacts only.
- 24/7 loop script was created but not left running (no long-running process started in this study).
- X/Twitter public mirrors and Kalshi/Polymarket leaderboards are blocked from this box; coverage relies
  on Google News-indexed X/Substack posts and public sports market feeds.
