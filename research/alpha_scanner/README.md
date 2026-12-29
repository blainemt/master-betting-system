# Alpha Info Scanner - 24/7 zero-Grok edge discovery

`alpha_info_scanner.py` is a standalone, stdlib-only, low-RAM scanner (~30 MB RSS measured) that
continuously finds sports-betting, quant, and prediction-market edge ideas from free public feeds.
It uses no LLM, no API keys, and no Grok tokens.

## Sources (all free, zero Grok)

| Family | Endpoint used | Notes from this box |
|---|---|---|
| Reddit | PullPush archive API (`api.pullpush.io`), direct Reddit fallback | Direct `reddit.com` JSON/RSS returns 403/429; PullPush works intermittently (429/timeouts retried); direct fallback is health-logged |
| arXiv | `export.arxiv.org/api/query` | 200 OK; rotating sport/quant queries with strict sport clauses |
| Google News RSS | `news.google.com/rss/search` | 200 OK; drives the open-web sniper queries incl. `site:` for Scribd, SSRN, Substack, Medium, YouTube, GitHub |
| GitHub | `api.github.com/search/repositories` | 200 OK with 6.5 s pacing (unauthenticated search limit 10/min); 403 is retried next cycle |
| Hacker News | `hn.algolia.com/api/v1/search` | 200 OK; complements Kalshi/Polymarket and sports analytics coverage |
| SSRN / Scribd direct | not scraped directly | SSRN direct 403; Scribd search page is a JS challenge; both covered through Google News RSS `site:` queries |
| DuckDuckGo / Bing | not used | DDG is challenge-blocked and Bing RSS ignores operators from this box |

Covered topics: core-6 sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB), parlay/positive-correlation
stacks, 1Q/1H markets, player props, CLV, sharp money and market microstructure, Kalshi/Polymarket,
injury/lineup mechanics, referee/umpire/weather/travel mechanics, options tail pricing, copulas,
market-making, Bayesian updating, YouTube quant/podcast content, beat-writer/injury feeds.

## Files

- `alpha_info_scanner.py` - the scanner (stdlib only; `--once`, `--dry-run`, `--daemon`)
- `ALPHA_DIGEST.md` - append-only top-decile findings per cycle (nothing here is EDGE; all PENDING AUDIT)
- `candidates/` - auto-generated hypothesis stubs for Claude / Freebuff / DAEX audit + `index.jsonl`
- `seen.jsonl` - dedupe ledger (canonical URL hash + normalized title hash + reject reasons)
- `followup_queue.json` - rabbit-hole follow-up searches (author's other work, public code/datasets, critiques)
- `state.json` - rotation cursor, source health, cycle counter, last summary
- `novelty_corpus.json` - compact term set from existing repo reports (novelty baseline, rebuilt daily)
- `run_alpha_scanner_loop.sh` - lightweight 24/7 loop launcher
- `alpha_scanner.log` - runtime log

## Run one cycle (tested first batch)

```bash
cd /workspace/master-betting/research/alpha_scanner
python3 alpha_info_scanner.py --once --max-jobs 16      # one full cycle, writes outputs
python3 alpha_info_scanner.py --dry-run --max-jobs 8    # fetch + score, print only, no writes
```

## Run 24/7

No `crontab` binary exists on this box, so use one of these:

1. **Loop script + nohup (simplest, recommended)**

   ```bash
   cd /workspace/master-betting/research/alpha_scanner
   nohup bash run_alpha_scanner_loop.sh >/dev/null 2>&1 &
   tail -f alpha_scanner.log
   ```

   Stop: `kill "$(cat alpha_scanner_loop.pid)"`.
   Knobs: `ALPHA_SCAN_INTERVAL_SEC` (default 1800), `ALPHA_SCAN_MAX_JOBS` (default 12),
   `ALPHA_SCAN_MAX_FOLLOWUPS` (default 2).

2. **tmux**

   ```bash
   tmux new-session -d -s alpha_scanner 'bash /workspace/master-betting/research/alpha_scanner/run_alpha_scanner_loop.sh'
   ```

3. **Built-in daemon mode**

   ```bash
   nohup nice -n 19 python3 /workspace/master-betting/research/alpha_scanner/alpha_info_scanner.py \
     --daemon --interval 1800 >> /workspace/master-betting/research/alpha_scanner/alpha_scanner.log 2>&1 &
   ```

4. **Cron (only if cron is installed on the host)**

   ```cron
   */30 * * * * cd /workspace/master-betting/research/alpha_scanner && nice -n 19 python3 alpha_info_scanner.py --once --max-jobs 12 >> alpha_scanner.log 2>&1
   ```

Single-instance safety: the script takes an `fcntl` lock on `.alpha_scanner.lock`; a second copy exits cleanly.

## How findings flow into the research loop

- Top-decile hits (10% quota, capped at 12/cycle, score floor + sport/betting scope gate) append to `ALPHA_DIGEST.md`.
- The best hits (score >= 5.8, testability >= 0.45, relevance >= 0.28, max 3/cycle) become hypothesis stubs in
  `candidates/CAND-YYYYMMDD-<slug>.md` with a hypothesis, test plan, and data note; `candidates/index.jsonl` is the machine index.
- High-signal hits enqueue 2-3 rabbit-hole follow-ups (author, code/dataset, critique) in `followup_queue.json`;
  the next cycles run them before the rotating sniper queries.
- Deterministic scoring uses three axes only: (a) novelty vs existing repo reports/candidates,
  (b) concrete testability on historical data, (c) direct relevance to 85-95%+ parlay legs,
  positive-correlation stacks, and 1Q/1H markets. Generic picks, promos, DFS lineups, game previews,
  regulation news, recruiting posts, and soccer/tennis/UFC/other off-sport items are rejected.

## Standing-order compliance

Read-only research: never opens `*.db`/WAL/SHM (master.db, odds_hist.db, pm.db, snapshots.db), never touches
recorders, `scripts/kalshi_refresh_loop.sh`, stall_watchdog, port 8787, forever2.sh, live models, running
processes, or the Dec 27+ holdout. No bets, no trading APIs, no git commit/push. Writes only inside
`research/alpha_scanner/`.
