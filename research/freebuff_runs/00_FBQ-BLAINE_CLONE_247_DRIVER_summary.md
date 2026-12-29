# 00_FBQ-BLAINE_CLONE_247_DRIVER - Study Summary

**Owners:** Sam (Systems/Uptime) + Sora (Roadmap) - zero-Grok-burn executive research driver.
**Date:** 2026-12-28 (PT)

## Deliverables (explicit study paths)

- `research/ops/blaine_clone_247.py` - lightweight stdlib-only 24/7 Blaine-Clone driver
  (`--once`, `--dry-run`, `--json`, `--loop --interval-min 210`; fcntl single-instance lock;
  ~18 MB RSS; no SQLite, no network, no live APIs, no credential reads).
- `research/dreamer/BLAINE_DNA.md` - living playbook distilled from `BLAINE_STANDING_ORDERS.md`,
  `ORG_CHART_AND_KPIS.md`, `CLAUDE_TWIN_RUNBOOK.md`, `research/memory/BLAINE_INSTRUCTIONS.md`,
  `BULLETPROOF_RECOVERY_BOOTSTRAP.md`, live ticket ledger (`data/real_kalshi_combos.jsonl`, streaming
  read-only), and live cash-out snapshot (`research/live_tracker/latest.json`). Regenerated every cycle
  with source fingerprints + learning deltas.
- `research/dreamer/BLAINE_CLONE_LOG.md` - append-only executive log (one section per cycle; latest section
  is the Morning Brief hook for Blaine's 8:00 AM PT Morning Brief).
- Runtime state/logs (not committed): `research/dreamer/blaine_clone_state.json`,
  `research/dreamer/logs/blaine_clone_247.log`, `.pid`, `.lock`.

## What each cycle does

1. **Learns & updates BLAINE_DNA.md**: distills standing orders, corrections, strategy instincts
   (1000x parlays with ease, `*PROT` always on, positive correlation, 1Q/1H/early-resolution YES & NO,
   barely-hit inverse lines, `EE²` across everything, zero false positives, frugal spend discipline,
   no selling picks), team map/KPIs, live ticket/cash-out pattern, and source-change deltas.
   No-overwrite guard checks `git ls-files --error-unmatch` before writing any `.md`/`.json` report
   (uses a versioned sibling if ever tracked).
2. **Inspects live state read-only**: UPTIME_LOG.md (checked root/research/ops/dreamer/freebuff paths;
   missing on box, `research/ops/heartbeat_latest.json` recorded as uptime proxy), DREAM_JOURNAL.md,
   BOARD_MEETING_MINUTES.md, LEADERBOARD.md (newest found: `research/edge_scout/LEADERBOARD.md`),
   PAPER_TEST_READY.md, plus Freebuff/Agent37/DAEX queue depth and Agent37 spend (rolling delta vs
   ~$1-$3/day discipline).
3. **Prompts the fleet automatically**: drops 1 sharp high-conviction EE² directive per cycle into
   `research/freebuff_runs/queue/` only when pending prompt files < `queue.json` `min_queued_target` (20);
   validates each brief with `validate_queue_brief.py` (default + `--strict`, CoS-064 guardrails) before
   atomic rename; logs push notes when the queue is thin, a lane is idle, research output stalls, or
   PAPER_TEST_READY has 0 candidates; runs `00_FBQ-...` prompts that the nonstop daemon picks up first.

## First cycle verified (2026-12-28T00:26 PT, cycle 1)

- Live snapshot: 622 settled ticket rows (26 wins / 585 losses, net +$192.81 on $1,780.48 staked);
  today's live tracker cash-out snapshot date 2026-12-28 with $0 sold yet (Dec 25/27 cash-out patterns
  kept in DNA prose).
- State: Freebuff pending prompt files 9 < target 20; queued items 16; Agent37 queue 0 / status idle /
  balance ~$106.17 / cumulative estimated spend ~$1.40; DAEX queue 5 / 2 of 5 lanes active.
- Push lines emitted: thin Freebuff queue (think 1000x), idle Agent37 Tier 2, 0 PAPER_TEST_READY
  candidates.
- Directive queued: `research/freebuff_runs/queue/00_FBQ-CLONE-20261228-0026-prot-always-on-1000x-floor-engine.md`
  (`*PROT always on: protected 85-95% floors into a 1000x parlay ladder with ease`) - passed
  `validate_queue_brief.py` default + `--strict` (rc=0).
- Logged Cycle 1 note in `research/dreamer/BLAINE_CLONE_LOG.md`; `BLAINE_DNA.md` written with source
  ledger + learning deltas.

## 24/7 launch

Launched detached (secrets env vars unset, no Grok usage):

```bash
setsid nohup python3 /workspace/master-betting/research/ops/blaine_clone_247.py --loop --interval-min 210 \
  >> /workspace/master-betting/research/dreamer/logs/blaine_clone_247.log 2>&1 < /dev/null &
```

- Running PID `764974` (verified in `ps`; `research/dreamer/logs/blaine_clone_247.pid`), RSS ~17.6 MB.
- Next cycle due about 3.5 h after the previous cycle (sleeps to due time; state-driven so restarts do
  not double-run). Single-instance `fcntl.flock` on `research/dreamer/logs/blaine_clone_247.lock`.
- Runs every 3-4 h (default 210 min = 3.5 h; `--interval-min` configurable).

## Hard human boundary (baked into driver + directives)

Research, simulation, sandboxes, and bottleneck fixes only. The driver never places live bets, never
calls trading APIs, never edits live production code, never opens or touches protected DBs
(`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `:8787`), never touches Dec 27+ holdout data,
never sends external messages, and never reads credential files. Only real Blaine approves live promotions.

## Not verified / notes

- `UPTIME_LOG.md` does not exist at the checked candidate paths; the driver records it as missing and
  attaches `research/ops/heartbeat_latest.json` as an uptime proxy.
- `research/ops/heartbeat_latest.json` is stale (2026-12-26 19:46 PT) but readable.
- No git commit/push was made (new files remain untracked). No existing git-tracked study report was
  overwritten. No database was opened; no heavy compute was run; no prediction dumps were created.
- `research/freebuff_runs/maker_fill_simulator.py` is referenced in the guardrail text but the available
  copy on the box is `research/freebuff_runs/fbq667_work/maker_fill_simulator.py`; directives mention both.
