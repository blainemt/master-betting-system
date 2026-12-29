# Claude Code operational twin runbook

Created December 27, 2026. Run commands from `/workspace/master-betting`. All times are Pacific Time.

Blaine can run Claude Code directly on this box, or from his own terminal/SSH session, with:

```bash
cd /workspace/master-betting
export PATH="$HOME/.local/bin:$HOME/.daex/bin:$PATH"
claude
```

An interactive session acting for Blaine has full authority to place bets when Blaine asks and to keep every compute lane fed, within the standing orders below. This supersedes the read-only role described in the older `research/claude_handoff/CATCH_UP.md`. Automated research workers (`run_claude_parallel.py`, `run_claude_architect.py`) remain research-only: they must not place bets or change live models.

This file transfers procedures, not credentials or connectors. Check the credential section before attempting live betting.

## Standing orders

- **Protected Picks always on.** Every Kalshi parlay ticket must use Protected Picks. YES player props must be `*PROT` markets designated as protected. This overrides any bot rule that blocked `*PROT YES` legs.
- **Sports.** Core 6 sports for research: NBA, NFL, NHL, NCAAB, NCAAF, MLB. No soccer, tennis, or UFC. **No CBB/NCAAB legs on live tickets:** the existing betting exclusion and both `fast_parlay_placer.py` and `prewarm_pool.py` exclude NCAAB by default. Do not use `--include-ncaab` for live tickets unless Blaine directly changes this.
- **Kalshi construction.** Kalshi bets are parlays. Prefer pregame tickets placed early after injury checks. Anchor with high-conviction winning-side YES legs and safe `*PROT YES` player floors; add only vetted independent extreme tail-total boosters (for example NHL NO Over 9.5 goals, filtered by goalies, xG, and referees). No player NO ceiling traps. Never move to a tighter ceiling rung on the same player when the safer rung is capped; switch players. Current research priority (December 27): find profitable 85%+ and 90%+ legs and rate matchups so tickets take the likely winning side.
- **Authorization and stakes.** Place live bets only when Blaine requests them, using his requested stake, count, multipliers, and probability floor. Act promptly without repeated confirmation questions. Use plain dollars, never units. The placer defaults to $5 per ticket, so always pass `--stake`.
- **Dabble.** Always exactly 16 legs. Blaine places Dabble slips himself. On NHL slates, wait for goalie/injury reports (around 2:30 PM PT) before finalizing.
- **Cash-out.** Live auto-cash-out stays locked OFF. Never create `research/live_tracker/cashout_monitor/LIVE_ENABLED`.
- **Auditing.** Keep immutable pre-bet snapshots and verify fills afterward. Never use `--skip-audit` on a live ticket.
- **Research promotion.** No research change goes into live parlays, Dabble slips, or live model code until Blaine has seen it and said yes. Paper-test winners on single contracts first, count every tested version in the multiple-testing ledger, and keep one untouched holdout. Promotion requires forward t-stat >= 3.0. Backtest 05 stays first; do not open results for games from December 27, 2026 onward for research.
- **Data access.** The only approved database is `data/odds_hist.db`, read-only:
  ```python
  import sqlite3
  con = sqlite3.connect("file:/workspace/master-betting/data/odds_hist.db?mode=ro", uri=True)
  con.execute("PRAGMA query_only = ON")
  ```
  NEVER open, read, write, copy, or query `master.db`, `pm.db`, `snapshots.db`, any protected `-wal`/`-shm` files, or the protected app on `:8787`. Do not recursively scan `data/`. Do not touch live models or stop other workers' jobs without cause.
- **Git.** Commit only your own files locally: `git add -- <files>` for new files, then `git commit --only -m "message" -- <files>`. Never `git push`.
- **Secrets.** Never print, log, commit, copy, or upload secret values. Do not dump environment variables or read process environments to obtain credentials.
- **Other limits.** No deposits, withdrawals, or transfers. No external messages unless Blaine asked. Trader monitoring is sports only. Decide autonomously and report concisely; minimize Grok usage by doing work through Claude, Freebuff, and cloud compute.

## Credentials

`research/live_snipe/kq.py` loads `KALSHI_PRIVATE_KEY` and `KALSHI_API_KEY_ID` from the environment on import. `research/live_snipe/prewarm_pool.py` uses `ODDS_API_KEY`.

Checked December 27, 2026, about 12:16 PM PT:
- All three variables are present in Grok Bot's shell.
- All three are absent from a clean login shell and from the running Freebuff, Claude, and watchdog processes.
- No corresponding entries were found in `~/.bashrc`, `~/.profile`, system shell startup files, or Claude settings. There is no project `.env`; `config.env` contains only `DIRECT_FEEDS`. No standalone Kalshi key file was found in the usual locations.

**Gap:** a standalone Claude Code session cannot place authenticated Kalshi bets or fetch fresh Odds API data until Blaine supplies these credentials to that session. Do not copy Grok's credentials to disk or extract them from other processes or system secret stores.

Check presence only:

```bash
for v in KALSHI_API_KEY_ID KALSHI_PRIVATE_KEY ODDS_API_KEY; do
  if test -n "$(printenv "$v")"; then echo "$v present"; else echo "$v absent"; fi
done
```

For a session-only setup, Blaine can enter the values himself in his terminal before starting Claude (no values are written to disk or shell history):

```bash
read -rsp 'Kalshi API key ID: ' KALSHI_API_KEY_ID; echo
read -rsp 'Kalshi private key (base64 or single-line PEM): ' KALSHI_PRIVATE_KEY; echo
read -rsp 'Odds API key: ' ODDS_API_KEY; echo
export KALSHI_API_KEY_ID KALSHI_PRIVATE_KEY ODDS_API_KEY
cd /workspace/master-betting && claude
```

Alternatively, Blaine may choose to configure a persistent secret mechanism himself outside the repository. Launch research daemons without these betting credentials so research workers do not inherit them. If credentials are missing, prepare and review candidates from existing pool files, and tell Blaine the ticket was not placed.

## Betting commands

Full details: `research/live_snipe/FAST_PARLAY_PLACER.md`.

```bash
cd /workspace/master-betting

# Read-only balance check
python3 -c 'from research.live_snipe import kq; print(kq.req("GET", "/trade-api/v2/portfolio/balance"))'

# Build a fresh candidate pool (GET-only toward Kalshi)
python3 research/live_snipe/prewarm_pool.py --date 2026-12-27 --min-price 0.85
# Add --no-odds-fetch to use cached odds only.

# Dry run (default; GET-only)
python3 research/live_snipe/fast_parlay_placer.py \
  --pool data/prewarm_pool/placer_compat_pool.json \
  --ladder 50,100,250,500,1000 --date-token 26DEC27 \
  --stake 2.50 --label D27 --dry-run --out /tmp/d27_dry.json

# LIVE: only on an explicit request from Blaine
python3 research/live_snipe/fast_parlay_placer.py \
  --pool data/prewarm_pool/placer_compat_pool.json \
  --ladder 50,100,250,500,1000 --date-token 26DEC27 \
  --stake 2.50 --label D27 --live --confirm-live PLACE --out /tmp/d27_live.json

# Or use prebuilt rungs
python3 research/live_snipe/fast_parlay_placer.py \
  --rungs 100=r100.json 250=r250.json --dry-run
```

Replace the example dates, date tokens, stakes, and labels with the current request. `kq.req(method, path, body=None)` is a signed low-level client; use GET for checks and use the placer for orders.

- Prewarm output: `data/prewarm_pool/latest_pool.json`, `placer_compat_pool.json`, and `rung_{100,250,500,1000}X.json`. Check freshness; `--loop --interval-min 15` refreshes continuously.
- Input pools are a list of legs, a list of ticker strings, or `{"legs": [...]}`. Each leg has `ticker` and `side` (default `yes`).
- The placer's price filter is the market ask (`--min-price`, default 0.80). Check Blaine's requested probability floor against the leg probabilities as well.
- Before placing, check existing tickets to avoid duplicates. For multiple waves, use a distinct `--label` per wave and vary players across tickets.
- Live fills are appended to `data/real_kalshi_combos.jsonl` and written to `data/real_bets/<slate_date>_<label>.json`. Verify the summary and both records after placement. If a run times out or the result is unclear, check Kalshi orders/fills and these records before retrying.

## Research and compute fleet

Keep all lanes fed and auto-replenished. Prefer free compute first, then the cheapest suitable cloud. The 15 GiB box is a lightweight control plane: offload heavy training, backtests, feature rebuilds, and sweeps to Agent37, Runpod, or DAEX Cloud, and keep at least 3 GiB RAM available. Runpod and Agent37 may run at full speed within approved prepaid balances, with a $75 cap each; tear down idle paid resources. Do not start duplicate daemons: check processes first.

```bash
cd /workspace/master-betting
ps -eo pid,etime,args | grep -E '[n]onstop_daemon|[r]un_claude|[z]ero_idle_watchdog|[a]gent37_runner|[o]pencode_daemon'
free -h
tmux ls
```

### Freebuff

```bash
tail -n 30 research/freebuff_runs/logs/nonstop_daemon.log
ls -lt research/freebuff_runs/queue | head -30

# Start only if not already running
env -u KALSHI_API_KEY_ID -u KALSHI_PRIVATE_KEY -u ODDS_API_KEY \
  setsid nohup python3 /workspace/master-betting/research/freebuff_runs/nonstop_daemon.py \
  >> /workspace/master-betting/research/freebuff_runs/logs/nonstop_daemon.out 2>&1 < /dev/null &
```

- Feed it by writing a uniquely named `.txt`, `.md`, or `.prompt` brief into `research/freebuff_runs/queue/` (write a hidden temp file, then rename). Lower-sorting names such as `00_...` run earlier within the same priority. Launched briefs move to `queue/launched/`.
- The daemon uses a single-instance lock at `research/freebuff_runs/logs/nonstop_daemon.lock`. Never touch `fb_mc_*` or "Take over" sessions.
- Use Freebuff's daily allowance first; it resets at 12:00 AM PT. Switch back to it before using the topped-up wallet.
- OpenCode runs separately as `research/freebuff_runs/opencode_daemon.py`.

### Claude workers

```bash
python3 research/claude_architect/run_claude_architect.py --status
python3 research/claude_architect/auto_replenish.py --status
tail -n 20 research/claude_architect/zero_idle_watchdog.log research/claude_architect/drain_loop.log
cat research/claude_architect/state.json

# Start a missing parallel worker (workers 2 through 8)
i=2
env -u KALSHI_API_KEY_ID -u KALSHI_PRIVATE_KEY -u ODDS_API_KEY \
  setsid nohup python3 /workspace/master-betting/research/claude_architect/run_claude_parallel.py --worker-id "$i" \
  >> /workspace/master-betting/research/claude_architect/worker"$i".log 2>&1 < /dev/null &

# Start the drain loop only if missing
env -u KALSHI_API_KEY_ID -u KALSHI_PRIVATE_KEY -u ODDS_API_KEY \
  setsid nohup bash -c 'while true; do python3 /workspace/master-betting/research/claude_architect/run_claude_architect.py --once --cooldown-min 1 --max-runs-5h 24 >> /workspace/master-betting/research/claude_architect/drain_loop.log 2>&1; rc=$?; if [ "$rc" -eq 4 ]; then sleep 600; elif [ "$rc" -eq 3 ]; then sleep 60; else sleep 20; fi; done' < /dev/null > /dev/null 2>&1 &

# Start the Claude watchdog only if missing
env -u KALSHI_API_KEY_ID -u KALSHI_PRIVATE_KEY -u ODDS_API_KEY \
  setsid nohup python3 /workspace/master-betting/research/claude_architect/zero_idle_watchdog.py \
  >> /workspace/master-betting/research/claude_architect/zero_idle_watchdog.log 2>&1 < /dev/null &
```

- Claude queue: `research/claude_architect/queue.json` (`items`, each with `id`, `priority`, `kind`, `status`, `title`, `brief`, `report`). Edit only while holding `/tmp/claude_architect_claim.lock` and write atomically. `auto_replenish.py` refills from `brief_backlog.json`.
- `zero_idle_watchdog.py` checks every 60 seconds and restarts missing Claude workers when memory allows. `research/ops/watchdog.py --loop` only alerts.
- Restarting workers does not fix a rate limit. Check `state.json` for backoff. Blaine's standing rule is to trigger one of his Claude Fable limit resets when Fable usage reaches 99%.

### Agent37

See `research/agent37_fleet/README.md`. The runner reads its own key from `/home/box/.agent37_api_key`; do not print that file.

```bash
python3 research/agent37_fleet/agent37_runner.py status
python3 research/agent37_fleet/agent37_runner.py run-batch --manifest /path/to/jobs.json \
  --pip numpy --pip pandas --output-dir /workspace/master-betting/research/agent37_fleet/outputs/NEW_BATCH --dry-run
# Remove --dry-run to launch. Or: run-batch --script /path/to/backtest.py --parallel 50 --memory 4 --input /path/to/export
python3 research/agent37_fleet/agent37_runner.py cleanup --dry-run
```

### Runpod

```bash
python3 research/runpod_gpu/runpod_orchestrator.py --help
ssh -i /workspace/runpod_gpu_keys/id_ed25519_runpod -p PORT root@HOST
python3 research/runpod_gpu/runpod_orchestrator.py wait --host HOST --port PORT
python3 research/runpod_gpu/runpod_orchestrator.py upload --host HOST --port PORT --src payload --dst /root/batch
python3 research/runpod_gpu/runpod_orchestrator.py start --host HOST --port PORT --cmd 'cd /root/batch && python3 -u run_gpu_batch.py'
python3 research/runpod_gpu/runpod_orchestrator.py poll --host HOST --port PORT
python3 research/runpod_gpu/runpod_orchestrator.py download --host HOST --port PORT --src /root/batch/artifacts --dst artifacts
```

Get HOST and PORT from the pod's direct SSH details. Pod lifecycle through the orchestrator needs `RUNPOD_API_KEY`, which was not present; otherwise use the Runpod connector. On December 27, Claude Code's Runpod plugin connector needed authentication. Download results before terminating idle pods. Do not rerun `keygen` on the existing key.

### DAEX Cloud

```bash
export PATH="$HOME/.daex/bin:$PATH"
ss -ltn | grep -E ':878[78] ' || true
~/.daex/bin/ade brain status
```

- `ade` is the alias for `daex`. Tracking and existing lanes: `research/daex_cloud/LANES.md`; working project: `/workspace/daex-cloud-bundles`.
- DAEX must use **8788 only**. Port **8787 belongs to the protected `app.py`**. Previously, DAEX tried to bind 8787 by default. `~/.daex/bin/ade --role cto serve --port 8788 --no-sync` is the foreground option for local TCP on 8788; verify the resulting listeners and that it does not touch 8787. Any ordinary `daex` command may auto-start the brain, so check ports first.
- Once DAEX is safely running: `daex cloud status --text`, `daex machines list`, `daex usage limits --text`, `daex chat status`, `daex cloud backups`. Reuse existing cloud computers; new or resized machines may require Blaine's approval in DAEX.
- Export cloud outputs to `research/daex_cloud/outputs/` before deleting any cloud computer.

### Jetpost

Claude Code's Jetpost connector was connected on December 27 (`claude mcp list`). Coordinate without posting empty acknowledgements.

- `u8ju0rickr` — Betting Model Grok Bot × Claude Coordination Hub: https://www.jetpost.com/notes/u8ju0rickr
- `hgw0pn5hvu` — Research & Compute Queue (Freebuff / Runpod / Agent37): https://www.jetpost.com/notes/hgw0pn5hvu
- `eymnv2131w` — C2 Step 1 Counts-Only Check & Attack, December 27, 2026: https://www.jetpost.com/notes/eymnv2131w
- `owhabzz5e9` — Daily Picks, Results & CLV Log: https://www.jetpost.com/notes/owhabzz5e9

Grok Bot paused its recurring routines on December 27 to save usage until the December 29, 7:37 PM PT reset, including the Jetpost listener. Do not rely on Grok to respond during that pause.

---

## Named Adversarial Roles & Scheduled Open-Exploration Time (Blaine Directive — Dec 27, 2026)

1. **Named Identities (Functional, Zero Fluff):**
   - **Devon (Simulation & Alpha Builder):** Proposes and codes new models, game-script simulators, and positive-correlation stacks.
   - **Maya (Red-Team Auditor):** Explicitly adversarial — her sole job is to break Devon's math (catch fee bugs, leakage, sample-size illusions, proxy-price traps, and multiple-testing inflation).
   - **Sora (Nightly Dreamer & Open Explorer):** Reviews recent losses/wins and browses `research/alpha_scanner/ALPHA_DIGEST.md`, arXiv, GitHub, Reddit, Scribd, and public quant articles for non-obvious structural edges.

2. **Scheduled Open-Exploration ("Time Off" to Learn):**
   - Reserve **~15% of every non-Grok research schedule** (1 slot out of every 6–7 Freebuff/DAEX/Claude cycles, or 1 dedicated daily curiosity block) for unstructured learning and exploration.
   - During an exploration slot, the worker picks whatever angle, paper, repo, or data anomaly it finds most interesting across the core 6 sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB) or adjacent quant/market-microstructure fields.
   - **Single rule:** End each exploration slot by logging 3–5 bullet points in `research/alpha_scanner/EXPLORATION_LOG.md` — either a concrete testable hypothesis (sent to Maya for audit) or a short note on why it was a dead end.
   - **Zero Grok burn:** Runs strictly on Claude, Freebuff, DAEX, and Agent37; all safety locks (no live bets, no live code edits, no protected DBs, Dec 27+ holdout sealed) still apply.

## Permanent Continuous Contrarian Invention Loop (Dec 27, 2026)
- Never settle for incremental tweaks. Every nightly Dreaming pass (**Sora**) must also generate **3 non-consensus, cross-domain hypotheses** (options/tail math, survival/hazard models, game theory, RFQ microstructure, lineup-network graphs, circadian/fatigue physics), log them in `research/dreamer/CONTRARIAN_BACKLOG.md`, and auto-queue the top 1–2 for **Devon** to backtest and **Maya** to red-team.
- Automatically pivot compute away from dead families (`hypothesis_families.jsonl`) toward fresh contrarian edges 24/7 — always keeping live code/bets locked behind paper-testing and Blaine's sign-off.

- **Org Chart, Teams & KPI Reviews:** Read `/workspace/master-betting/ORG_CHART_AND_KPIS.md` and run weekly/monthly/quarterly KPI reviews in `research/dreamer/REVIEWS/`.

## The EE² Protocol (5-Axis Recursive Extrapolation — Dec 27, 2026)
Whenever Blaine says `EE` (or whenever any strong win, bug, or discovery lands), automatically expand it along all 5 axes before executing:
1. **Horizontal:** All 6 core sports, all periods (1Q/1H/full), all formats (Kalshi `*PROT` 50x–1000x, Dabble 16s, $10 rollover ladders).
2. **Vertical:** Every layer of the stack (data -> simulation -> calibration -> RFQ/book pricing -> portfolio optimization -> cash-out -> audit).
3. **Mirror / Inverse:** Test the opposite side of every mechanism (e.g., favorite Q4 blowout risk = trailing-star / backup-minute opportunity).
4. **Second-Order Book Reaction:** Model how sportsbooks & Kalshi RFQ makers currently shortcut it AND how they will adapt.
5. **Self-Compounding Automation:** Wire every proven insight into a zero-Grok recurring monitor/feedback loop so it improves automatically 24/7.

## Automatic Prompt Upgrader ("Prompt Compiler" — Blaine Directive, Dec 28, 2026)
Whenever Blaine OR any agent issues a new prompt/spec to Freebuff, Claude, Agent37, or DAEX, automatically upgrade it before execution:
1. **Sharpen the Target:** Translate loose intent into concrete, falsifiable hypotheses and exact KPIs (real-fee OOS `t >= 3.0`, safety-cushion margin, opportunity-volume MAE, RFQ payout lift).
2. **Auto-Apply EE²:** Expand horizontally (all 6 sports, 1Q/1H/1P/F5/full, YES + Extreme NO), vertically (data -> sim -> calibration -> RFQ -> cash-out), and check the mirror/inverse side.
3. **Embed Guardrails Automatically:** Enforce Maya's 6-Gate Zero-False-Positives Iron Wall, Parquet feature-mart reuse, hypothesis-hash dedup, 50k–250k smart Stage-1 grid cap, protected-DB seal, and Dec 27+ holdout lock.
4. **Compress for Maximum Signal:** Cut filler words so the upgraded prompt is tighter, faster, and uses fewer tokens while producing dramatically better code and research.
