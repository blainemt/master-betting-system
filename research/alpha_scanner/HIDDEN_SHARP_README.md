# Hidden Sharp & Tool Discovery Crawler (zero-Grok)

`hidden_sharp_crawler.py` extends `research/alpha_scanner/` with a continuous,
stdlib-only, read-only crawler for two targets:

1. **Hidden / low-follower real sharps** (core 6 sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB).
   Anti-tout filter rejects promos, paid-pick sellers, VIP/Discord/Telegram, DFS pick'em promos,
   mainstream clout and generic picks. Score is **substance over clout** (CLV/calibration math,
   open code, microstructure, early injury/lineup/goalie mechanics, walk-forward verification).
   Public feeds do not expose follower counts, so a clout proxy is labelled instead.
2. **Game-changing tools** in `research/sandbox_league/TOOL_SCOUT.md`:
   (A) free/open-source wire queue and (B) paid upgrades ranked by ROI-per-dollar.

Nothing here is EDGE. Every candidate, method and hypothesis is **PENDING AUDIT / UNVERIFIED**.

## Files written

- `HIDDEN_SHARPS_PLAYBOOK.md` - discovered candidates, reverse-engineered methods, hypotheses, source health
- `hidden_sharp_candidates/` - backtestable hypothesis stubs + `index.jsonl` for Devon + Marcus
- `research/sandbox_league/TOOL_SCOUT.md` - free vs paid tool scout
- `research/sandbox_league/tool_scout_wiring_queue.json` - research-only wiring queue (owner approval)
- `hidden_sharp_state.json`, `hidden_sharp_seen.jsonl` - compact state and dedupe ledger
- `hidden_sharp_crawler.log` - runtime log

## Run

```bash
cd /workspace/master-betting/research/alpha_scanner
python3 hidden_sharp_crawler.py --version
python3 hidden_sharp_crawler.py --dry-run --max-jobs 8     # fetch + score, no writes
python3 hidden_sharp_crawler.py --once --max-jobs 16       # one cycle, writes reports
python3 hidden_sharp_crawler.py --daemon --interval 1800   # built-in 24/7 daemon
```

24/7 loop (no crontab binary exists on this box):

```bash
cd /workspace/master-betting/research/alpha_scanner
nohup bash run_hidden_sharp_loop.sh >/dev/null 2>&1 &
tail -f hidden_sharp_loop.out
kill "$(cat hidden_sharp_loop.pid)"
```

Knobs: `HIDDEN_SHARP_INTERVAL_SEC` (default 1800), `HIDDEN_SHARP_MAX_JOBS` (16),
`HIDDEN_SHARP_MAX_FOLLOWUPS` (2). Single-instance safety uses an `fcntl` lock on `.hidden_sharp.lock`.
Cron (if installed): `*/30 * * * * cd /workspace/master-betting/research/alpha_scanner && nice -n 19 python3 hidden_sharp_crawler.py --once --max-jobs 16 >> hidden_sharp_loop.out 2>&1`

## Sources & observed health on this box

| Family | Status |
|---|---|
| Google News RSS (X/Substack/Reddit/GitHub `site:` + open-web sniper queries) | Works; snippets are thin, so single-bet-slip X posts are rejected by design |
| GitHub search API (sharp builders + tools) | Works with 6.5 s pacing; occasional 403 rate-limit retried next cycle |
| Reddit PullPush archive | Intermittent (timeouts); direct Reddit returns 403; covered by GNews `site:reddit.com` fallback |
| PyPI JSON metadata lookup | Works; PyPI HTML search is challenge-limited from this box |
| HuggingFace datasets/models API | Works; filtered to sports data/betting tools |
| arXiv, Hacker News | Work |
| X/Twitter public mirrors (nitter/xcancel/poast) | Blocked/challenge from this box; health-logged; X coverage uses Google News index + handle parsing |
| Kalshi/Polymarket public sports feeds | Work (Kalshi series, Polymarket Gamma with gzip); leaderboard endpoints return 404/410 and are health-logged |
| Free-feed live probes | ESPN, MLB StatsAPI, NHL API, Bovada, Pinnacle guest, Kalshi, Polymarket OK; DraftKings sportscontent 403 with current headers |

## Hard-lock compliance

- Zero Grok / zero LLM tokens; no API keys; read-only HTTP.
- Never opens `master.db`, `odds_hist.db`, `pm.db`, `snapshots.db`, WAL/SHM, protected services (:8787),
  recorders, `scripts/kalshi_refresh_loop.sh`, stall_watchdog, forever2.sh, live models, or Dec 27+ holdout data.
- No bets, no trading APIs, no git commit/push. Never overwrites a git-tracked report (`safe_write` checks).
- New files only: `hidden_sharp_*`, `HIDDEN_SHARPS_PLAYBOOK.md`, `hidden_sharp_candidates/*`,
  `HIDDEN_SHARP_README.md`, `run_hidden_sharp_loop.sh`, and `research/sandbox_league/TOOL_SCOUT.md` +
  `tool_scout_wiring_queue.json`.
- Maker-priced hypotheses include the mandatory `maker_fill_simulator.py` guardrail; real-vig/real-ask
  gating and ET slate-date F3 coverage are written into every hypothesis stub.
