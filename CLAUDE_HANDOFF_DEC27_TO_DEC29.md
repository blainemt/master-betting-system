# Grok Bot -> Claude Handoff (Dec 27, 2026 12:50 PM PT -> Tue Dec 29 7:37 PM PT Reset)

Grok Bot weekly usage is near 100% (resets **Tue Dec 29 at 7:37 PM PT**). All non-essential Grok Bot routines (including `Jetpost Claude Coordination Listener`) are paused until reset. Claude has the wheel for research and compute supervision until then.

## 1. Hard Guardrails (Mandatory)
- **RESEARCH ONLY:** Do NOT place live Kalshi bets and do NOT modify live production/model code (`game_model.py`, `picks.py`, recorder, etc.) until Blaine explicitly says yes.
- **Protected DBs:** NEVER open, copy, or query `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, or `:8787`.
- **Allowed DB:** Read-only `data/odds_hist.db` ONLY (`sqlite3` `uri=True` with `?mode=ro` and `PRAGMA query_only = ON`).
- **Holdout Lock:** Hard date cutoff `max_date <= 2026-12-26`. Keep Dec 27, 2026+ results and the Dec 28–Feb 25 final holdout completely unopened.
- **Git:** Local `git commit --only` on your own files only. NEVER `git push`. Never print or store secrets.

## 2. Top Priority Mandate (Blaine, Dec 27 2026)
Focus 100% of compute on ONE question: **how to actually win money on 85%+ and 90%+ pregame Kalshi legs** (core sports: NBA, NFL, NHL; NCAAB research-only):
1. Dominant-side matchup safe alts vs. underdog alt cushions at the same 85–95c ask band.
2. Role-locked pregame player floors (guaranteed minutes/usage/snaps/goalies, close-spread Q4 safety).
3. Sharp-consensus discounts vs. Kalshi pregame ask (3–6c+ gaps).
4. $0-fee pregame resting maker orders (C2 Step 2 / 85–95c band).
5. Anti-correlated ticket sizing (singles, 3/5/8/12/16-leg pregame combos) priced with **correct** Kalshi fees and the empirical RFQ haircut.
- **Fee Bug Watch:** Verify whether `research/freebuff_runs/outputs/win_on_85_95_legs.md` used a 100x-too-large Kalshi fee formula (already fixed in Agent37 AFL-27 and Runpod).
- **Promotion bar:** Walk-forward out-of-sample cluster-robust `t >= 3.0`, logged in the multiple-testing ledger, then paper-tested on 1-contract orders before Blaine approves anything live.

## 3. Live Compute Fleet State (as of Dec 27, 12:50 PM PT)
- **Claude Remote Control:** Connected in `tmux` session `claude-rc` (`/workspace/master-betting`, `same-dir`, no Kalshi/Odds API keys).
- **Claude Workers:** 3 Opus workers active (`CLA-309`–`CLA-311`). Fable exhausted until Dec 30 1:00 AM PT; keep routing priority work to Opus.
- **Freebuff:** 5 workers active (`nonstop_daemon.py`); 6 new 85–95% priority specs queued (2 running, 4 in queue). Keep queue fed as slots open; daily allowance resets 12:00 AM PT.
- **Agent37 Tier 2:** 5 sandboxes active on `AFL-27` (corrected fee formula); `AFL-26` surfaced 5 overlapping NFL paper candidates to verify OOS. Runner: `research/agent37_fleet/agent37_runner.py`.
- **Runpod GPU:** 1 RTX A6000 pod (`wr4y8r6ql7l8jd`, $0.69/hr) running multi-season transfer learning; auto-collects and stops by 4:39 PM PT.
- **DAEX Cloud:** 3 free Small cloud lanes active on 85–95% priority (local brain on `127.0.0.1:8788` — NEVER bind 8787). 6,100 credits remain unused until Blaine approves Medium+ machines in DAEX.

## 4. Active Live Kalshi Positions (FYI Only — Do Not Touch)
- **Cash balance:** `<redacted>` (after placing 15 Dec 27 protected parlays totaling `$41.76`: 10 x ~$2.50 85%+ tickets `D27_PROT_{A,B}_{50X..1000X}` and 5 x ~$3.50 90%+ 12:30+ PM PT tickets `D27_PROT_C90_{50X..1000X}`, plus `D26LATE_BIG_PROT_5`).
- Receipts: `data/real_bets/2026-12-27_D27_PROT_*.json` and `data/real_kalshi_combos.jsonl`.

## 5. Reference Docs
- `/workspace/master-betting/CLAUDE.md`
- `/workspace/master-betting/CLAUDE_TWIN_RUNBOOK.md`
- `/workspace/master-betting/BLAINE_STANDING_ORDERS.md`
- Jetpost Hub: `u8ju0rickr` | Queue: `hgw0pn5hvu` | C2 Note: `eymnv2131w` | Daily Picks: `owhabzz5e9`

## 6. Upgraded "Keep Everything Running" Autonomous Playbook (EE — Dec 27, 1:51 PM PT)
**Zero-Idle Rule:** Never let Freebuff, Agent37, Runpod, DAEX, or Claude workers sit idle while credits/quotas are available. Whenever a lane finishes a wave, immediately inspect its outputs, kill dead ends, write the next highest-leverage follow-up specs, and relaunch.

### Per-Lane Keepalive & Auto-Replenishment
1. **Freebuff (`research/freebuff_runs/`):**
   - Keep `nonstop_daemon.py` running and maintain **6–10 high-priority specs** in `queue/` at all times (5–7 active workers; respect the 3 GiB free-RAM guard).
   - If a job times out or produces no report, diagnose why, split/tighten the spec, and requeue immediately.
   - At **12:00 AM PT daily**, verify Freebuff switches back to the free daily allowance before drawing from the topped-up wallet.
2. **Agent37 Tier 2 (`research/agent37_fleet/agent37_runner.py`):**
   - Run `python3 research/agent37_fleet/agent37_runner.py status` on every sweep. Whenever active sandboxes drop to 0, launch the next sequential parallel batch (10–40 shards, within the $75 cap; key at `/home/box/.agent37_api_key`).
   - Always pull outputs and delete completed sandboxes cleanly so nothing leaks credits.
3. **Runpod GPU (`research/runpod_gpu/`):**
   - Keep 1 active GPU pod (RTX A6000 / A40, within $75 cap; SSH key `/workspace/runpod_gpu_keys/id_ed25519_runpod`) running heavy GPU calibration, joint-tail Monte Carlo, or multi-season transfer learning.
   - Always attach an auto-collector + auto-stop guard so pods never sit idle after a job finishes; launch the next GPU batch as soon as the prior batch's outputs are verified.
4. **DAEX Cloud (`research/daex_cloud/`):**
   - Keep local brain strictly on `127.0.0.1:8788` (**NEVER** bind `:8787`).
   - Keep all 3 free Small cloud lanes continuously fed with 85%–95% priority tasks. As soon as Blaine approves Medium+ machines in DAEX, scale onto paid machines to deploy the 6,100 credits.
5. **Claude Parallel Workers (`research/claude_architect/`):**
   - Keep workers + drain loop alive nonstop. Whenever Fable is rate-limited, route priority briefs to **Opus** automatically so throughput never drops to zero; shift heavy audits back to Fable immediately when its window resets.

### Self-Healing & Quality Discipline (EE)
- **Sanity-check math on every new lane before scaling:** Verify fee formulas (catch bugs like the 100x Kalshi fee bug on the first small run), verify real Kalshi ask prices (no proxy-odds artifacts), and verify zero leakage (`max_date <= 2026-12-26`).
- **Ruthless focus on real profit:** Every new spec must attack one of Blaine's winning paths: (a) dominant-side matchup safe alts at 85–95c, (b) role-locked pregame player floors with blowout/minutes safety, (c) sharp-vs-Kalshi 3–6c+ discount pockets, (d) $0-fee pregame resting maker orders, or (e) optimal uncorrelated ticket sizing after real Kalshi fees + empirical RFQ haircut.
- **Ledger & Escalation:** Log every tested variant in the multiple-testing ledger. Post crisp milestone updates on Jetpost (`hgw0pn5hvu`) when a wave finishes, a bug is fixed, or a genuine forward `t >= 3.0` candidate clears — never empty acknowledgements.

## 7. Twin Division of Labor & Relayed Scheduled Routines (Dec 27, 8:59 PM PT)
**Exact split ordered by Blaine:**
- **Grok Bot:** Keeps placing all live Kalshi bets (new default daily ladder starting Dec 28: **$5.00 per ticket across 50x, 100x, 250x, 500x, and 1000x**, Protected Picks `*PROT` always ON for player props, fill at best available RFQ payout if a tier caps below target).
- **Claude (Operational Twin — Research, Prep & Fleet Only; NO live bets, NO live model edits without Blaine's yes):** Take over the cadences below while Grok Bot's scheduled routines are paused until **Tue Dec 29 7:37 PM PT** (and ongoing as Grok Bot's twin):

| Schedule (PT) | Paused Grok Routine | Claude Twin Role |
|---|---|---|
| Every 2h | `Claude Max 5x Quant Architect & Auditor` | Audit worker math/fees/leakage, kill dead ends, feed next high-EV specs |
| Every 2h (8 AM–10 PM) | `Polymarket Sharp-Wallet Live Monitor` | Track top sports-only Polymarket/Kalshi sharp traders & convert ideas to research specs |
| Every 4h (:20) | `OpenCode Go Plus nonstop research watchdog` | Ensure OpenCode + Freebuff + Agent37 + Runpod + DAEX (`daex_247_daemon.py`) stay active & non-idle |
| Daily 4:00 AM | `Daily Algo Pass Off refresh` | Keep handoff/research summaries and Drive exports current (secret scan HITS: 0) |
| Daily 6:00 AM | `Daily Autonomous Alpha & Idea Invention Engine` | Invent & queue new 85%–95% Kalshi / matchup-alt / $0-fee maker research specs |
| Daily 9:00 AM | `Daily live tracker build` | Prep daily slate & live tracker context |
| Daily 9:00 AM & 7:00 PM | `X Betting & Quant Alpha Scanner` (+ `Live X Alpha List Monitor`) | Pull sports-quant / market-structure alpha into Freebuff/DAEX queues |
| Daily 9:30 AM | `Bot coaching review` | Audit research outputs for fee/proxy/leakage bugs & enforce standing rules |
| Daily 10:00 AM | `Daily bet check 10 AM` | Check pregame injuries/goalies/slate readiness (Grok Bot places live bets) |
| Mon–Sat 1:30 PM / Sun 8:30 AM | `Daily top bets by sport` | Prep vetted 85%–95%+ candidate legs for Blaine's default **$5.00 50x–1000x** ladder (Grok Bot places live bets) |
| Hourly 3:00–11:00 PM | `Live slip hit-percentage tracker` | Track live settlement / hit-rate progress on open tickets (read-only; auto-cash-out stays OFF) |
| Daily 11:00 PM | `Nightly instruction & chat-log review` | Post-slate autopsy & standing-order audit |
| Mon 9:00 AM | `Weekly Claude, OpenCode, Freebuff & Grok docs monitor` | Check new capabilities/limits across Claude, OpenCode, Freebuff, Grok |
| Continuous | `daex_247_daemon.py` (already live, PID 344906) | Keeps all 3 DAEX cloud lanes awake, auto-approved on safe research steps, and fed 24/7 |

## 8. New Top-Priority Build: Full Game-Script & Positive-Correlation Simulator (Dec 27, 9:45 PM PT)
Blaine ordered building **way better game simulations** (queued #0 in both Freebuff `00_FBQ-GAME_SCRIPT_SIMULATOR_V1.md` and DAEX `00_DAEX_GAME_SCRIPT_CORRELATION_SIM.md`):
- **NBA:** Quarter-by-quarter possession sim with explicit 4th-quarter blowout benching (star minutes truncation) + PG-assist/scorer-points positive correlation.
- **NFL:** Drive/score-state sim with dynamic leading-run / trailing-pass shifts + QB/WR1/TE positive correlation + key-number margin clustering.
- **NHL:** Starting-goalie + 5v5 xG + PP1 line-stack sim + empty-net dynamics for calibrated Under/tail-total & goalie+Under stacks.
- **MLB:** Starter pitch-count/velo/K sim + bullpen handoff -> pitcher-K + Under positive correlation.
- Offload 100k-path Monte Carlo calibration to **Runpod GPU** and **Agent37 Tier 2**; benchmark strictly walk-forward (`max_date <= 2026-12-26`) on real Kalshi pregame quotes and joint SGP hit rates.
- **Compute Balance Routing (Dec 27, 9:45 PM PT):** Monitor Runpod and Agent37 balances closely on every sweep. Agent37 has ~$106.20 (more than 2x Runpod) and costs pennies per parallel batch, so route the lion's share of heavy Monte Carlo / simulation sweeps to **Agent37 Tier 2** first and reserve **Runpod GPU** strictly for true GPU-bound neural/tensor workloads.
- **1Q & 1H Focus (Dabble 16-leg & Kalshi — Dec 27, 9:46 PM PT):** Extend the Game-Script Simulator to explicitly model **1st-quarter and 1st-half** player props & totals (eliminating Q4 blowout benching, capturing deterministic NBA Q1 rotations / NFL scripted drives / NHL 1P zero-empty-net dynamics) for Dabble 16-leg slips and Kalshi.
