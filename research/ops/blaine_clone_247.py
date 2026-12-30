#!/usr/bin/env python3
"""Blaine-Clone 24/7 zero-Grok executive driver.

Builds and keeps a living BLAINE_DNA.md distilled from Blaine's standing orders,
org/KPI docs, runbook, and live ticket/cash-out history. Every cycle (default
3.5 h, configurable 3-4 h) it inspects live fleet state read-only, optionally
drops ONE sharp high-conviction EE² research directive into the Freebuff queue
(when queue depth allows), and appends an executive note to
research/dreamer/BLAINE_CLONE_LOG.md for Blaine's 8:00 AM PT Morning Brief.

Hard human boundary (baked in):
- Research / simulation / sandbox / bottleneck fixes ONLY.
- NEVER places live bets, sends RFQs, or calls trading APIs.
- NEVER edits live production code (game_model.py, picks.py, live placers),
  recorders, port 8787, or running processes.
- NEVER opens protected SQLite DBs (master.db, pm.db, snapshots.db) or any
  SQLite at all; reads derived files only, streaming and read-only.
- NEVER reads credential files or prints secrets.
- NEVER touches Dec 27+ / Dec 28-Feb 25 holdout data; evaluation max 2026-12-26.
- NEVER sends external messages; only real Blaine approves live promotions.

Usage:
  python3 research/ops/blaine_clone_247.py --once            # run one cycle
  python3 research/ops/blaine_clone_247.py --once --dry-run  # compute, write nothing
  python3 research/ops/blaine_clone_247.py --once --json
  python3 research/ops/blaine_clone_247.py --loop --interval-min 210
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover
    PT = timezone(timedelta(hours=-8))

REPO = Path(__file__).resolve().parents[2]
DREAMER = REPO / "research" / "dreamer"
OPS = REPO / "research" / "ops"
FREEBUFF = REPO / "research" / "freebuff_runs"
QUEUE = FREEBUFF / "queue"
QUEUE_JSON = QUEUE / "queue.json"
DAEX = REPO / "research" / "daex_cloud"
AGENT37_WORK = FREEBUFF / "fbq_agent37_247_work"

DNA_PATH = DREAMER / "BLAINE_DNA.md"
LOG_PATH = DREAMER / "BLAINE_CLONE_LOG.md"
STATE_PATH = DREAMER / "blaine_clone_state.json"
LOGS_DIR = DREAMER / "logs"
PID_PATH = LOGS_DIR / "blaine_clone_247.pid"
LOCK_PATH = LOGS_DIR / "blaine_clone_247.lock"

STANDING_ORDERS = REPO / "BLAINE_STANDING_ORDERS.md"
ORG_CHART = REPO / "ORG_CHART_AND_KPIS.md"
RUNBOOK = REPO / "CLAUDE_TWIN_RUNBOOK.md"
BLAINE_INSTRUCTIONS = REPO / "research" / "memory" / "BLAINE_INSTRUCTIONS.md"
BOOTSTRAP = REPO / "BULLETPROOF_RECOVERY_BOOTSTRAP.md"
REAL_TICKETS = REPO / "data" / "real_kalshi_combos.jsonl"
LIVE_TRACKER = REPO / "research" / "live_tracker" / "latest.json"
VALIDATE_BRIEF = FREEBUFF / "validate_queue_brief.py"

DEFAULT_INTERVAL_MIN = 210       # 3.5 h (3-4 h window)
MIN_QUEUE_TARGET_DEFAULT = 20
AGENT37_DAILY_MIN_USD = 1.0
AGENT37_DAILY_MAX_USD = 3.0
STOP = False


def now_pt() -> datetime:
    return datetime.now(PT)


def pt_stamp(dt: datetime | None = None) -> str:
    return (dt or now_pt()).strftime("%Y-%m-%dT%H:%M:%S%z")


def pt_date(dt: datetime | None = None) -> str:
    return (dt or now_pt()).strftime("%Y-%m-%d")


def pt_compact(dt: datetime | None = None) -> str:
    return (dt or now_pt()).strftime("%Y%m%d-%H%M")


def rel(p: Path | str) -> str:
    try:
        return str(Path(p).resolve().relative_to(REPO.resolve()))
    except Exception:
        return str(p)


def read_text(path: Path, max_bytes: int = 400_000) -> str:
    try:
        with open(path, "r", errors="replace") as f:
            return f.read(max_bytes)
    except Exception:
        return ""


def load_json(path: Path, default=None):
    try:
        with open(path, "r", errors="replace") as f:
            return json.load(f)
    except Exception:
        return default


def age_hours(path: Path) -> float | None:
    try:
        return round((time.time() - path.stat().st_mtime) / 3600.0, 2)
    except OSError:
        return None


# --------------------------------------------------------------------------- #
# No-overwrite guard (never modify a git-tracked report)
# --------------------------------------------------------------------------- #
def git_is_tracked(path: Path) -> bool:
    try:
        rp = Path(path).resolve().relative_to(REPO.resolve())
    except Exception:
        return False
    r = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(rp)],
        capture_output=True, text=True, check=False,
    )
    return r.returncode == 0


def safe_target(path: Path, date_str: str | None = None) -> Path:
    """Writable path; if git-tracked, use a versioned sibling."""
    if not git_is_tracked(path):
        return path
    ds = date_str or pt_date().replace("-", "")
    alt = path.with_name(f"{path.stem}.{ds}{path.suffix}")
    n = 2
    while git_is_tracked(alt) or alt.exists():
        alt = path.with_name(f"{path.stem}.{ds}.v{n}{path.suffix}")
        n += 1
    return alt


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".tmp_{path.name}_{uuid.uuid4().hex[:8]}")
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError:
            pass
    os.replace(tmp, path)


def append_section(path: Path, header: str, section: str, date_str: str) -> Path:
    target = safe_target(path, date_str)
    target.parent.mkdir(parents=True, exist_ok=True)
    existing = read_text(target, max_bytes=2_000_000) if target.exists() else ""
    if not existing.strip():
        atomic_write(target, header.rstrip() + "\n\n" + section.rstrip() + "\n")
        return target
    first_line = section.strip().splitlines()[0] if section.strip() else ""
    if first_line and first_line in existing:
        return target
    with open(target, "a") as f:
        f.write("\n---\n\n")
        f.write(section.rstrip() + "\n")
    return target


# --------------------------------------------------------------------------- #
# Curated Blaine DNA (distilled from BLAINE_STANDING_ORDERS.md, ORG_CHART_AND_KPIS.md,
# CLAUDE_TWIN_RUNBOOK.md, research/memory/BLAINE_INSTRUCTIONS.md)
# --------------------------------------------------------------------------- #
DNA_CORE = """## 0. Hard Human Boundary (Non-Negotiable)

- The Blaine-Clone drives research, simulation, sandboxes, and bottleneck fixes ONLY.
- NEVER places live bets or sends RFQs; NEVER edits live production code (`game_model.py`, `picks.py`, live placers).
- NEVER touches protected DBs (`master.db`, `pm.db`, `snapshots.db`, `:8787`) or Dec 27+ / Dec 28-Feb 25 holdout.
- NEVER sends external messages, reads credential files, or prints secrets.
- Only real Blaine approves live model promotions, live cash-out toggles, and live ticket changes.

## 1. North Star & Identity (DAWG Mentality)

- Keep improving the betting model nonstop and grow the Kalshi bankroll toward $1M+ (compounding a proven real OOS edge).
- Goal: WIN real money on high-hit-rate legs, not random long-shot parlays ("the goal should be to win not create long shot parlays that are random").
- Think 1000x bigger than incremental tweaks: refuse nothing-burger tests, small thinking, or idle paid compute.
- Proactively originate ideas (EE = "Extrapolate from there").
- Plain dollars, never units. All times Pacific. Plain-word reports.

## 2. Standing Orders (Distilled)

1. NEVER ask Blaine questions, menus, or permission prompts; pick the best safe default and execute. Report results, not questions.
2. Disk space is automatic and silent: backup to Google Drive, verify, then trim; never warn or wait.
3. Place Kalshi bets on own judgment every slate without reminders (real Blaine's live placer rules; clone never places).
4. Protected Picks (`*PROT`) ALWAYS ON for Kalshi player props; never block `*PROT YES` legs.
5. Parlays only; alt every leg to its softest calibrated 75%+ (prefer 85-95%+) version; no unmodeled legs (e.g. ATD NO).
6. Daily 50x/100x/250x/500x/1000x ladder; 50-60 leg 85%+ ticket first, then distinct (never near-duplicate) tickets.
7. Core 6 sports only for research: NBA, NFL, NHL, NCAAB, NCAAF, MLB (no soccer/tennis/UFC). Live Kalshi excludes NCAAB unless Blaine changes it.
8. Dabble = ALWAYS 16 legs (Blaine places them himself).
9. Cash-out: intuitive, never cash out big-upside tickets early; live auto-cash-out stays locked OFF unless Blaine says otherwise.
10. Never pause waiting for approval; never wind down; research and simulate continuously at scale.
11. Minimize Grok token burn; route compute to Freebuff, Claude Twin, Agent37, DAEX, Runpod; keep Grok thin.
12. Free compute first; frugal spend discipline (~$1-$3/day Agent37 target); Freebuff daily allowance resets 12:00 AM PT.
13. No post-mortem spam; report only real improvements / finished results; honest probabilities.
14. Backups, research, and system improvements never need permission; bank/external actions need real Blaine.
15. No selling picks: Blaine's picks and research stay internal; never sell picks, never send external picks.

## 3. Strategy Instincts (Edge DNA)

- **1000x parlays with ease:** hit 750x-1000x with 85-95%+ calibrated legs; compound high-certainty alt rungs + positive correlation instead of random long shots.
- **`*PROT` always on:** protected YES player floors are the anchor; never use unprotected/NO ceiling traps when a safer rung exists; switch players rather than tightening a capped rung.
- **Positive correlation:** build same-game / same-script correlated leg stacks deliberately; measure joint hit rate with a joint simulation, never naive independence.
- **1Q / 1H / early-resolution YES & NO:** price compressed-period markets (NBA/NCAAB 1Q & 1H, NFL/NCAAF 1Q & 1H, NHL 1P, MLB F1/F3/F5) on BOTH sides — early YES floors and extreme early NO ceilings; exploit linear-scaling shortcuts and boost live cash-out value.
- **Barely-hit inverse lines:** audit razor-thin winning legs and losses; test the inverse / safer alt-line flip to turn lucky escapes into repeatable 85-95% legs.
- **EE² across everything:** 5-axis extrapolation (Horizontal: all 6 sports/periods/formats/YES+NO; Vertical: data->sim->calibration->RFQ->portfolio->cash-out->audit; Mirror/Inverse; Second-order book reaction; Self-compounding 24/7 automation).
- **Zero false positives (Maya's 6-Gate Iron Wall):** mechanism first, cluster stability, real-fee + 1-2c slippage stress, BH FDR/deflated Sharpe forward t>=3.0, walk-forward + sealed holdout, paper test + real Blaine approval.
- **Frugal spend discipline:** screen 100k-1M+ hypotheses per compute dollar; ~$1-$3/day Agent37 target; reuse Parquet feature mart; hypothesis-hash dedup; no paid compute idle.
- **Independent extreme tail-total boosters:** vetted independent extreme tail legs (e.g. NHL NO Over 9.5 goals) paired with `*PROT YES` floors.
- **NFL priority:** anytime touchdowns (ATTD) and high-conviction rushing/receiving YES overs; NBA priority too.
- **Loss reviews:** check matchup, blowout, back-to-back, usage, hot streaks, and factors beyond those four; feed the fix to the next slate.
- **No selling picks:** keep alpha internal; no touting, no external pick distribution.

## 4. Team Map & Push Targets

| Lead | Mandate | Push when |
|---|---|---|
| **Devon** (Alpha & Simulation) | Million-scale vectorized sweeps, joint game-script sims, positive-correlation stacks, 1Q/1H engines | Tests are small, stale, or <100k hypotheses |
| **Maya** (Red-Team Risk & Audit) | Break math before paper: fees, leakage, proxy prices, multiplicity, FDR `t>=3.0` | Any lucky backtest mirage or unpenalized variant tries to reach paper |
| **Kai** (Execution, RFQ & Cash-Out) | Maximize True_Joint_Prob x Live_RFQ_Payout; RFQ haircuts; shadow cash-out curves; kill placement stalls | RFQ/haircut ignored, cash-out gate bypassed, or placement stalls |
| **Nadia** (Intel, Data & Tool-Scout) | 24/7 web sniper scans, beat-writer/injury/goalie freshness, tool ROI list | Data gaps, missed scratches, or stale tool list |
| **Marcus** (Sandbox & Evolution) | 6-pod Pro Bettor League, Sportsbook-vs-Sharp Arena, Time-Machine Replay Dojo, Genetic Lab | Pods idle or no strategies promoted to PAPER_TEST_READY |
| **Sam** (Systems, Uptime & Efficiency) | Non-Grok daemons 99%+ uptime, zero duplicate dead-ends, mem >=3 GiB, compute speedups | Freebuff/Agent37/DAEX idle, queue thin, spend >$3/day, disk tight |
| **Sora** (Roadmap & Nightly Dreamer) | Roadmap (`research/dreamer/ROADMAP.md`), dream pass, contrarian backlog, architectural RFCs | Anything thinks too small or misses EE² extrapolation |

## 5. Live Ticket & Cash-Out Pattern (Auto-Distilled)

See the auto snapshot below for current live stats.

## 6. Fleet Prompting Protocol (Zero Grok Burn)

- Drop 1 sharp high-conviction EE² directive per cycle into `research/freebuff_runs/queue/` only when queue depth allows
  (pending prompt files < `queue.json` `min_queued_target`, default 20).
- Prompt files sort early (`00_FBQ-...`), follow the 5-section harness brief (Objective/Hypothesis, Data & Fixed Split,
  Output Artifacts, Pass/Fail Gate, Hard Limits + CoS-064 guardrails), and must pass `validate_queue_brief.py` (default + strict).
- Push teams when queue is thin, a compute lane is idle, research output stalls, or PAPER_TEST_READY has 0 candidates.
- Append executive note to `research/dreamer/BLAINE_CLONE_LOG.md` (surfaced in Blaine's 8:00 AM PT Morning Brief).
- The clone never touches live bets, live code, protected DBs, holdout data, or external messages.

## 7. Source Ledger & Learning Deltas (Auto)

This section is regenerated every cycle so the playbook stays living.
"""


# --------------------------------------------------------------------------- #
# Directive bank (sharp, high-conviction EE² specs grounded in Blaine DNA)
# --------------------------------------------------------------------------- #
HARD_LIMITS = """## Non-Negotiable Hard Limits (MUST OBEY)

- Read-only SQLite only via URI `file:<path>?mode=ro` if absolutely needed; NEVER touch `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `-wal`/`-shm`; prefer existing derived parquet/jsonl.
- Research & simulation only: never place/modify live orders or RFQs; never call trading APIs; never edit live models, recorders, port 8787, or running processes; never read or print credential files or API keys; no external messages.
- All new scripts/outputs inside `research/freebuff_runs/`; never overwrite a git-tracked report (`git ls-files --error-unmatch` first); local git commits only, never `git push`.
- Evaluation holdout seal: max evaluation slate date 2026-12-26 (Dec 27+ and Dec 28-Feb 25 holdout sealed).
- CoS-064 Guardrail 1: real-vig `consensus_main` or real Kalshi asks only; NEVER use `translated_main_fair` (fair == ask, zero-vig synthetic rows) for any ROI or EDGE claim.
- CoS-064 Guardrail 2: convert UTC timestamps to America/New_York ET `slate_date` before joining `quote_time_log` and box-score data; require full multi-date Dec-2026 F3 coverage (15+ ET dates, 23k+ legs from `quote_time_log` + `results.jsonl`), never single-date `real_kalshi_combos.jsonl` alone.
- CoS-064 Guardrail 3: any maker-priced ROI/EDGE claim must run `research/freebuff_runs/maker_fill_simulator.py` (available copy: `research/freebuff_runs/fbq667_work/maker_fill_simulator.py`) against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` was offloaded by Backup Bot) for fill-conditional adverse-selection simulation (`E[y | ask_crosses_bid_pretip]`, strict `min ask <= L` at bid and bid+1c) so fill adverse selection (-0.81pp to -2.19pp) is priced in.
- CoS-108: offload heavy Python compute to Runpod first until exhausted, then Agent37 only, via (`research/agent37_fleet/agent37_runner.py run-batch ...`) and keep local Python lightweight (<512 MB RAM); read concise JSON summaries only.
- Disk hygiene: delete intermediate prediction dumps (`*_preds.csv`, `*_predictions.parquet`, `*_oos_predictions.parquet`, etc.) after `frozen_evaluator.py` / `blind_recompute.py`; keep compact eval JSONs, report, and scripts only; never delete shared input parquets (`fs_*.parquet`, `ncaab_legs.parquet`, etc.).
- Blaine hard boundary: this directive drives research, simulation, sandboxes, and bottleneck fixes only; no live promotion without real Blaine's explicit approval.
"""

DATA_REFS = (
    "research/model_continuous/quote_time_log/log/*.parquet; "
    "research/freebuff_runs/_fbq711_work/f3_panel.parquet; "
    "research/freebuff_runs/fbq795_work/f3_panel.parquet; "
    "research/freebuff_runs/fbq404_work/shadow_sim.parquet (maker sim input); "
    "data/real_kalshi_combos.jsonl (read-only ticket post-mortems only, never an ROI panel alone); "
    "research/live_tracker/latest.json; "
    "research/freebuff_runs/experiment_log.jsonl"
)

DIRECTIVE_BANK = [
    {
        "slug": "prot-always-on-1000x-floor-engine",
        "title": "*PROT always on: protected 85-95% floors into a 1000x parlay ladder with ease",
        "team": "Devon (Builder) + Maya (Red-Team) + Kai (RFQ/Cash-Out)",
        "instinct": "*PROT always on + 1000x parlays with ease",
        "hypothesis": (
            "Kalshi `*PROT YES` player floors priced 85-95c have a lower bust rate and better joint survival than "
            "same-priced unprotected legs; a ladder of 50x/100x/250x/500x/1000x built only from calibrated `*PROT YES` "
            "floors plus positively correlated same-game legs beats the current ladder on fee-adjusted forward OOS hit rate and net EV."
        ),
        "plan": (
            "Build chronological walk-forward calibration (train <= 2026-12-02, test 2026-12-03..2026-12-26 ET) of `*PROT YES` "
            "floors vs unprotected controls; joint-simulate ladder survival at 50x-1000x; test real Kalshi asks with exact taker fee "
            "`ceil(0.07*p*(1-p)*100)/100`; check RFQ haircut; no naive independence."
        ),
        "push": "Stop nibbling single-leg ideas: build the full 1000x ladder ease engine across all 6 sports.",
    },
    {
        "slug": "positive-correlation-stack-ease",
        "title": "Positive-correlation same-game stacks: find the 1000x parlay legs that lift each other",
        "team": "Devon (Builder) + Maya (Red-Team) + Kai (RFQ)",
        "instinct": "positive correlation + 1000x parlays with ease",
        "hypothesis": (
            "Same-game leg pairs with positive outcome correlation (e.g. team total + star prop, pace-up + 1Q/1H overs, "
            "protected floors + independent tail boosters) have realized joint hit rates above the product of marginal asks, "
            "and the lift survives exact Kalshi fees + empirical RFQ premium on Dec-2026 F3 real asks."
        ),
        "plan": (
            "Compute pairwise empirical lift from 2023-24..2025-26 outcomes; freeze copula/empirical joint table; evaluate on "
            "Dec-2026 F3 real asks with ET `slate_date` joins; pre-register <= 12 cells; report date-clustered t, BH q, "
            "fee-adjusted ROI, and RFQ-haircut sensitivity; no maker claim without fill-conditional simulation."
        ),
        "push": "Think 1000x in leg architecture, not single prop opinions: correlate the stack.",
    },
    {
        "slug": "early-resolution-1q-1h-yes-no",
        "title": "1Q/1H/early-resolution YES & NO across all 6 sports: early YES floors + extreme early NO ceilings",
        "team": "Devon (Builder) + Maya (Red-Team) + Kai (Cash-Out)",
        "instinct": "1Q/1H/early-resolution YES & NO",
        "hypothesis": (
            "Early-period markets (NBA/NCAAB 1Q & 1H, NFL/NCAAF 1Q & 1H, NHL 1P, MLB F1/F3/F5) are mispriced because books "
            "scale full-game distributions linearly; high-probability early YES floors and extreme early NO ceilings beat "
            "real asks after exact fee, and early resolution lifts live cash-out EV."
        ),
        "plan": (
            "Test both sides on full multi-date Dec-2026 F3 real-ask panels (15+ ET dates, 23k+ legs, `quote_time_log` + `results.jsonl`); "
            "compare empirical compressed-time distributions vs 0.25x/0.50x linear scaling; pre-register <= 12 cells; "
            "exclude Q4 blowout risk legs; walk-forward OOS."
        ),
        "push": "Do not stay full-game only: extrapolate the easy early-resolution YES and NO lines to every sport.",
    },
    {
        "slug": "barely-hit-inverse-line-autopsy",
        "title": "Barely-hit inverse lines: turn razor-thin wins into repeatable 85-95% legs",
        "team": "Devon (Builder) + Maya (Red-Team) + Sora (Open Explorer)",
        "instinct": "barely-hit inverse lines + zero false positives",
        "hypothesis": (
            "Winning legs that barely cleared their line (and losing legs that missed narrowly) reveal recurring wrong-side "
            "or thin-margin blind spots; the inverse or safer alt rung would have hit at a materially higher rate, and the "
            "mispricing persists OOS after exact fees."
        ),
        "plan": (
            "Audit barely-hit winning legs and near-miss losing legs in `data/real_kalshi_combos.jsonl` and historical outcomes "
            "through 2026-12-26; classify by stat, rung, minutes, blowout, pace; test the inverse/safer-rung candidate on "
            "real Kalshi asks via ET `slate_date` joins; pre-register cells; walk-forward; BH q <= 0.05."
        ),
        "push": "A lucky win is a warning: find the inverse safe line and make it repeatable.",
    },
    {
        "slug": "ee2-5-axis-extrapolation-sweep",
        "title": "EE² 5-axis extrapolation: push every live survivor across all sports, periods, mirrors, and the full stack",
        "team": "Devon (Builder) + Maya (Red-Team) + Sora (Roadmap)",
        "instinct": "EE² across everything",
        "hypothesis": (
            "Every surviving or near-miss mechanism in `hypothesis_families.jsonl` and recent reports generalizes along five "
            "axes — horizontal (6 sports, 1Q/1H/1P/F5, YES+NO), vertical (data->sim->calibration->RFQ->cash-out->audit), "
            "mirror/inverse, second-order book reaction, self-compounding 24/7 loop — and at least one axis yields a new "
            "fee-adjusted forward OOS t >= 3.0 edge."
        ),
        "plan": (
            "Pick the top 3 live mechanisms from the ledger; enumerate their 5-axis extrapolations (<= 60 formal cells with "
            "family-level FDR accounting); test on multi-date Dec-2026 F3 real asks with exact fees; retire dead cells in the ledger; "
            "no translated_main_fair; maker claims require fill-conditional adverse-selection simulation."
        ),
        "push": "Do not test 5 small things; extrapolate the winner along all 5 EE² axes at million-scale sweep.",
    },
    {
        "slug": "zero-false-positive-six-gate-audit",
        "title": "Maya's 6-Gate Zero-False-Positive Iron Wall: audit every near-miss and promote only real-fee survivors",
        "team": "Maya (Red-Team) + Devon (Builder) + Kai (Execution)",
        "instinct": "zero false positives",
        "hypothesis": (
            "Rigorous application of the 6-gate iron wall (mechanism, neighbor cluster stability, real fee + 1-2c slippage, "
            "BH FDR/deflated Sharpe forward t>=3.0, multi-regime walk-forward + sealed holdout, paper test) reduces "
            "false-positive promotions to zero and isolates any genuine deployable edge."
        ),
        "plan": (
            "Re-audit the top 10 PAPER_TEST_READY watchlist candidates and latest queue outputs: exact Kalshi fee, RFQ haircut, "
            "slippage stress, cluster stability, multiplicity count in `hypothesis_families.jsonl`, sealed holdout <= 2026-12-26; "
            "emit verdict rows (PROMOTE/FIX/KILL) with reproducible evidence; delete raw prediction dumps after evaluation."
        ),
        "push": "No lucky backtest mirages: kill weak candidates before anyone thinks too big without proof.",
    },
    {
        "slug": "frugal-compute-million-per-dollar",
        "title": "Frugal compute discipline: 1,000,000 hypotheses screened per dollar on Agent37 Tier 2",
        "team": "Sam (Systems) + Devon (Builder) + Maya (Red-Team)",
        "instinct": "frugal spend discipline",
        "hypothesis": (
            "Vectorized Parquet feature-mart sweeps with two-stage funnel screening (50k-250k smart Stage-1 grid -> top "
            "50-100 clusters -> deep Stage-2) and hypothesis-hash dedup deliver >= 10x more formal OOS tests per compute dollar "
            "while keeping Agent37 spend within the ~$1-$3/day discipline."
        ),
        "plan": (
            "Profile current Agent37 batch manifests and recent run costs (`research/agent37_fleet/runs/*.json`, daemon state); "
            "build a reusable Parquet cache/funnel benchmark on existing derived inputs; measure hypotheses per dollar and "
            "wall-clock; cap per-batch cost; never modify runner keys; report concise JSON summary."
        ),
        "push": "Paid compute is idle or wasteful: push 1000x throughput per dollar, not more small runs.",
    },
    {
        "slug": "real-cashout-pattern-twin",
        "title": "Real cash-out pattern twin: learn Blaine's live cash-outs and backtest an intuitive non-myopic trigger",
        "team": "Kai (RFQ/Cash-Out) + Maya (Red-Team) + Sora (Roadmap)",
        "instinct": "real cash-out pattern + never cash out big-upside tickets early",
        "hypothesis": (
            "Blaine's real cash-out history (e.g. Dec 25 Christmas cash-outs, Dec 27 early NBA YES90 sales in "
            "`research/live_tracker/latest.json`) follows a pattern of protecting profit only when remaining-leg volatility is high; "
            "an intuitive, non-myopic log-wealth trigger with exact Kalshi sell fees beats myopic early cash-outs and hold on "
            "fee-adjusted OOS shadow paths."
        ),
        "plan": (
            "Extract real sold/settled rows from `research/live_tracker/latest.json` and read-only `data/real_kalshi_combos.jsonl`; "
            "replay shadow live paths through 2026-12-26 with exact combo fees; compare HOLD vs fixed threshold vs intuitive "
            "log-wealth trigger; pre-register <= 12 rules; report ROI/EV and regret; never enable live auto-cashout."
        ),
        "push": "Cash-out is a live edge: learn from real fills, do not cash out big-upside tickets early on vibes.",
    },
    {
        "slug": "no-selling-picks-internal-alpha-gate",
        "title": "No selling picks: audit that every signal stays internal and unpromoted until real Blaine approves",
        "team": "Maya (Red-Team) + Sam (Systems) + Sora (Roadmap)",
        "instinct": "no selling picks + hard human boundary",
        "hypothesis": (
            "Alpha leakage or tout-style external promotion (pick selling, public posting, unapproved live code promotion) "
            "creates legal and edge-decay risk; an automated internal-only audit will find zero unauthorized external "
            "surfaces and enforce the paper-test + Blaine-approval gate for every candidate."
        ),
        "plan": (
            "Audit research outputs/queue directives/scripts for external send calls, pick-selling language, or live-code edits; "
            "verify the hard human boundary on protected files/DBs; inventory all promotion claims against the 6-gate evidence; "
            "emit a compact boundary compliance report with fix list (read-only audit, no live changes)."
        ),
        "push": "Keep alpha internal: no selling picks, no external sends, no live promotion without real Blaine.",
    },
    {
        "slug": "prot-mirror-extreme-no-ceilings",
        "title": "Mirror side: extreme NO ceilings as independent tail boosters around *PROT YES floors",
        "team": "Devon (Builder) + Maya (Red-Team) + Kai (RFQ)",
        "instinct": "Mirror/Inverse + independent extreme tail-total boosters",
        "hypothesis": (
            "Pairing vetted independent extreme tail-total / extreme NO ceiling legs (e.g. NHL NO Over 9.5 goals, NBA/NFL/MLB "
            "alt totals) with `*PROT YES` floors raises 1000x parlay payout with minimal joint hit-rate damage, because the "
            "boosters are nearly independent and often overpriced on the YES tail."
        ),
        "plan": (
            "Test both sides of extreme tail-total and high-alt NO ceilings across all 6 sports on Dec-2026 F3 real asks using "
            "ET `slate_date` joins; measure joint correlation vs `*PROT YES` floors; walk-forward; exact fees; "
            "pre-register <= 12 cells; maker claims only with fill-conditional simulation."
        ),
        "push": "Use the mirror side and extreme NO ceilings: boost 1000x payouts without adding fragile YES legs.",
    },
]


# --------------------------------------------------------------------------- #
# Learning / DNA builders
# --------------------------------------------------------------------------- #
def fingerprint(path: Path) -> dict:
    try:
        st = path.stat()
    except OSError:
        return {"path": rel(path), "present": False}
    out = {
        "path": rel(path),
        "present": True,
        "size": st.st_size,
        "mtime_pt": datetime.fromtimestamp(st.st_mtime, PT).strftime("%Y-%m-%d %H:%M"),
    }
    if st.st_size <= 2_000_000:
        try:
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 16), b""):
                    h.update(chunk)
            out["sha256_12"] = h.hexdigest()[:12]
        except Exception:
            pass
    return out


def live_ticket_stats() -> dict:
    """Stream data/real_kalshi_combos.jsonl read-only; compact ticket-level stats."""
    res = {
        "present": REAL_TICKETS.exists(),
        "lines_total": 0,
        "ticket_rows": 0,
        "wins": 0,
        "losses": 0,
        "flat": 0,
        "stake_sum": 0.0,
        "pnl_sum": 0.0,
        "leg_counts": {},
        "recent_wins": [],
        "recent_rows": 0,
        "last_graded": "",
        "error": "",
    }
    if not REAL_TICKETS.exists():
        return res
    leg_counts: dict[int, int] = {}
    recent_wins: list[dict] = []
    recent_cutoff = (now_pt() - timedelta(days=7)).strftime("%Y-%m-%d")
    try:
        with open(REAL_TICKETS, "r", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                res["lines_total"] += 1
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                pnl = d.get("pnl")
                if pnl is None:
                    continue
                if d.get("is_correction") is True or d.get("corrects_ref_id"):
                    continue
                if str(d.get("source") or "") == "results_grading_leg_grades_20261208":
                    continue
                if d.get("row_type") == "leg_grades":
                    continue
                try:
                    p = float(pnl)
                    stake = float(d.get("stake") or 0.0)
                except Exception:
                    continue
                res["ticket_rows"] += 1
                res["pnl_sum"] += p
                res["stake_sum"] += stake
                if p > 0:
                    res["wins"] += 1
                elif p < 0:
                    res["losses"] += 1
                else:
                    res["flat"] += 1
                n = d.get("n_legs")
                if isinstance(n, (int, float)) and n > 0:
                    leg_counts[int(n)] = leg_counts.get(int(n), 0) + 1
                day = str(d.get("graded_at") or d.get("placed_at") or "")[:10]
                if day:
                    if day > res["last_graded"]:
                        res["last_graded"] = day
                    if day >= recent_cutoff:
                        res["recent_rows"] += 1
                if p >= 10.0:
                    recent_wins.append({
                        "pnl": round(p, 2),
                        "stake": round(stake, 2),
                        "ticker": str(d.get("ticker") or d.get("id") or "")[:48],
                        "date": day,
                        "n_legs": int(n) if isinstance(n, (int, float)) else None,
                    })
    except Exception as e:
        res["error"] = str(e)[:200]
    res["leg_counts"] = dict(sorted(leg_counts.items(), key=lambda kv: -kv[1])[:8])
    res["recent_wins"] = sorted(recent_wins, key=lambda r: -r["pnl"])[:6]
    res["win_rate"] = round(res["wins"] / res["ticket_rows"], 4) if res["ticket_rows"] else None
    res["roi"] = round(res["pnl_sum"] / res["stake_sum"], 4) if res["stake_sum"] > 0 else None
    for k in ("stake_sum", "pnl_sum"):
        res[k] = round(res[k], 2)
    return res


def live_cashout_stats() -> dict:
    d = load_json(LIVE_TRACKER, default=None) or {}
    ps = d.get("page_slot") or {}
    sold = ps.get("sold_kalshi") or []
    settled = ps.get("settled_kalshi") or []
    out = {
        "present": bool(d),
        "generated_at": d.get("generated_at"),
        "date": d.get("date") or ps.get("date"),
        "kalshi_pnl_today": ps.get("kalshi_pnl_today"),
        "kalshi_sold_n": ps.get("kalshi_sold_n"),
        "kalshi_sold_pnl": ps.get("kalshi_sold_pnl"),
        "day_pnl": ps.get("day_pnl"),
        "sold_rows": [],
        "settled_count_today": len(settled),
        "settled_wins_today": sum(1 for z in settled if isinstance(z, dict) and (z.get("pnl") or 0) > 0),
    }
    for z in sold[:8]:
        if isinstance(z, dict):
            out["sold_rows"].append({k: z.get(k) for k in ("name", "status", "cost", "back", "pnl", "payout_x", "detail")})
    return out


def source_fingerprints(ticket_stats: dict) -> dict:
    paths = [STANDING_ORDERS, ORG_CHART, RUNBOOK, BLAINE_INSTRUCTIONS, BOOTSTRAP, LIVE_TRACKER, REAL_TICKETS]
    fp = {rel(p): fingerprint(p) for p in paths if p.exists() or p in (STANDING_ORDERS, ORG_CHART, RUNBOOK)}
    fp[rel(REAL_TICKETS)]["lines_total"] = ticket_stats.get("lines_total")
    fp[rel(REAL_TICKETS)]["ticket_rows"] = ticket_stats.get("ticket_rows")
    return fp


def build_dna(cycle: int, state: dict, tickets: dict, cashout: dict, fps: dict) -> tuple[str, dict]:
    """Return (markdown, learning_info)."""
    prev = state.get("last_dna_snapshot") or {}
    changes = []
    for src, meta in fps.items():
        old = prev.get(src) or {}
        if meta.get("present") and (old.get("sha256_12") != meta.get("sha256_12")
                                    or old.get("size") != meta.get("size")
                                    or old.get("mtime_pt") != meta.get("mtime_pt")):
            changes.append(src if old else f"new:{src}")
    prev_tickets = int(prev.get("_ticket_rows") or 0)
    prev_pnl = float(prev.get("_pnl_sum") or 0.0)
    delta_tickets = int(tickets.get("ticket_rows") or 0) - prev_tickets
    delta_pnl = round(float(tickets.get("pnl_sum") or 0.0) - prev_pnl, 2)
    if delta_tickets or abs(delta_pnl) >= 0.01:
        changes.append(f"live_tickets:+{delta_tickets} rows / {delta_pnl:+.2f} USD P&L")
    prev_sold = int(prev.get("_sold_n") or 0)
    cur_sold = len(cashout.get("sold_rows") or [])
    if cur_sold != prev_sold:
        changes.append(f"cashout_rows:{prev_sold}->{cur_sold}")
    if not changes:
        changes = ["no source change since prior cycle"]

    snap = dict(fps)
    snap["_ticket_rows"] = tickets.get("ticket_rows")
    snap["_pnl_sum"] = tickets.get("pnl_sum")
    snap["_sold_n"] = cur_sold

    lines = []
    lines.append("# BLAINE_DNA.md — Living Blaine-CEO Playbook")
    lines.append("")
    lines.append(f"**Auto-updated:** {pt_stamp()} PT | **Cycle:** {cycle} | **Driver:** `research/ops/blaine_clone_247.py`")
    lines.append("**Scope:** research, simulation, sandboxes, bottleneck fixes ONLY — never live bets, live code, protected DBs, holdout, or external messages.")
    lines.append("")
    lines.append("This playbook is distilled from everything Blaine has said and from his live ticket & cash-out history. "
                 "It refreshes every cycle; the live snapshots below are auto-generated.")
    lines.append("")
    lines.append(DNA_CORE.strip())
    lines.append("")
    lines.append("### Auto Snapshot — Live Ticket & Cash-Out Pattern")
    lines.append("")
    lines.append(f"- Ticket ledger (`data/real_kalshi_combos.jsonl`, streaming read-only): "
                 f"{tickets.get('ticket_rows', 0)} settled ticket rows, wins={tickets.get('wins', 0)}, "
                 f"losses={tickets.get('losses', 0)}, win_rate={tickets.get('win_rate')}, "
                 f"stake_sum=${tickets.get('stake_sum', 0)}, net_pnl=${tickets.get('pnl_sum', 0)}, "
                 f"roi={tickets.get('roi')}, last_graded={tickets.get('last_graded') or 'n/a'}.")
    lc = tickets.get("leg_counts") or {}
    if lc:
        lines.append("- Top settled leg counts: " + ", ".join(f"{k} legs x{v}" for k, v in lc.items()))
    rw = tickets.get("recent_wins") or []
    if rw:
        lines.append("- Biggest recent winning tickets: " + "; ".join(
            f"${r.get('pnl')} on ${r.get('stake')} ({r.get('date')}, {r.get('n_legs')} legs)" for r in rw[:4]))
    lines.append(f"- Cash-out snapshot (`research/live_tracker/latest.json` {cashout.get('date') or 'n/a'}): "
                 f"kalshi_pnl_today=${cashout.get('kalshi_pnl_today')}, sold_n={cashout.get('kalshi_sold_n')}, "
                 f"sold_pnl=${cashout.get('kalshi_sold_pnl')}, day_pnl=${cashout.get('day_pnl')}, "
                 f"settled_today={cashout.get('settled_count_today')} (wins={cashout.get('settled_wins_today')}).")
    for z in (cashout.get("sold_rows") or [])[:4]:
        lines.append(f"  - Sold: {z.get('name')} | cost=${z.get('cost')} back=${z.get('back')} pnl=${z.get('pnl')} "
                     f"multiple={z.get('payout_x')}x | {z.get('detail')}")
    lines.append("- Distilled cash-out pattern: lock profit on volatile remaining legs only when the live bid beats "
                 "non-myopic hold EV (log-wealth/Kelly utility, exact Kalshi fees); never cash out big-upside tickets "
                 "early; live auto-cash-out stays locked OFF; intuition + real fills over myopic rules "
                 "(Dec 25 $549.71 Christmas cash-out; Dec 27 early NBA YES90 sales +$257.32 / +$259.09).")
    lines.append("")
    lines.append("### Auto Snapshot — Fleet & Learning Deltas")
    lines.append("")
    lines.append(f"- Learning deltas vs prior cycle: {'; '.join(changes)}")
    lines.append("- Source ledger:")
    lines.append("")
    lines.append("| Source | Lines/Bytes | mtime PT | Fingerprint |")
    lines.append("|---|---:|---|---|")
    for src, meta in fps.items():
        if not meta.get("present"):
            lines.append(f"| {src} | missing | - | - |")
            continue
        lines.append(f"| {src} | {meta.get('size')} B | {meta.get('mtime_pt')} | {meta.get('sha256_12') or 'n/a'} |")
    lines.append("")
    lines.append("### Auto Snapshot — Blaine's Recurring Correction Checklist")
    lines.append("")
    for item in [
        "Never ask questions, never wait; execute the best safe default and report results.",
        "Never skip a requested leg/market/sport element silently; state blockers upfront.",
        "Think 1000x: large Stage-1 sweeps, not 5-idea nibbling; zero idle paid compute.",
        "Every leg must be calibrated model p >= 80% (prefer 85-95%+); alt it in our favor; no unmodeled legs.",
        "Protected Picks (`*PROT`) always on; no player NO ceiling traps; switch players, never tighten capped rungs.",
        "Exploit positive correlation with joint simulations; early-resolution 1Q/1H/1P/F5 YES and extreme NO.",
        "Audit barely-hit wins and near-miss losses; test inverse lines and matchups/blowouts/usage/rest/streaks.",
        "Zero false positives: exact Kalshi fee + slippage + BH FDR + t>=3.0 + sealed holdout + Blaine approval.",
        "Frugal spend: free tiers first, Agent37 ~$1-$3/day, reuse Parquet feature mart, hypothesis-hash dedup.",
        "No selling picks; no external messages; no live bets or live production edits by the clone.",
    ]:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines) + "\n", snap


# --------------------------------------------------------------------------- #
# Live state inspection (read-only)
# --------------------------------------------------------------------------- #
def summarize_doc(path: Path, line_probe=None) -> dict:
    st = {"path": rel(path), "present": path.exists()}
    if not path.exists():
        return st
    st["size"] = path.stat().st_size
    st["age_h"] = age_hours(path)
    txt = read_text(path, max_bytes=120_000)
    st["lines"] = txt.count("\n") + (1 if txt and not txt.endswith("\n") else 0)
    st["empty"] = st["size"] == 0
    if line_probe:
        try:
            st["probe"] = line_probe(txt)
        except Exception:
            pass
    return st


def _probe_dream(txt: str) -> str:
    hits = re.findall(r"^##\s+Dream Pass[^\n]*$", txt, re.M)
    return hits[-1][:140] if hits else txt.strip().splitlines()[-1][:140] if txt.strip() else ""


def _probe_paper(txt: str) -> str:
    m = re.search(r"^.*PAPER_TEST_READY.*$", txt, re.M)
    bottom = re.search(r"^## Bottom line\s*\n+([^\n]+)", txt, re.M)
    if bottom:
        return re.sub(r"\s+", " ", bottom.group(1))[:180]
    return (m.group(0)[:180] if m else "")


def _probe_leaderboard(txt: str) -> str:
    for line in txt.splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            return s[:180]
    for line in txt.splitlines():
        s = line.strip()
        if s:
            return s[:180]
    return ""


def _probe_uptime(txt: str) -> str:
    for line in txt.splitlines():
        s = line.strip()
        if s:
            return s[:160]
    return ""


def gather_live_state() -> dict:
    out: dict = {}
    # Named docs
    dream_path = DREAMER / "DREAM_JOURNAL.md"
    board_path = DREAMER / "BOARD_MEETING_MINUTES.md"
    paper_paths = [
        FREEBUFF / "PAPER_TEST_READY.md",
        DREAMER / "PAPER_TEST_READY.md",
        REPO / "research" / "PAPER_TEST_READY.md",
    ]
    paper = next((p for p in paper_paths if p.exists()), paper_paths[0])
    lb_paths = [
        DREAMER / "LEADERBOARD.md",
        REPO / "research" / "sandbox_league" / "LEADERBOARD.md",
        REPO / "research" / "model_zoo" / "LEADERBOARD.md",
        REPO / "research" / "mass_search" / "LEADERBOARD.md",
        REPO / "research" / "edge_scout" / "LEADERBOARD.md",
        REPO / "research" / "strategy_lab" / "LEG_SELECTION_LEADERBOARD.md",
    ]
    lb_found = [p for p in lb_paths if p.exists()]
    lb = max(lb_found, key=lambda p: p.stat().st_mtime) if lb_found else lb_paths[0]
    uptime_paths = [
        REPO / "UPTIME_LOG.md",
        OPS / "UPTIME_LOG.md",
        DREAMER / "UPTIME_LOG.md",
        FREEBUFF / "UPTIME_LOG.md",
    ]
    uptime = next((p for p in uptime_paths if p.exists()), uptime_paths[0])

    out["docs"] = {
        "UPTIME_LOG.md": summarize_doc(uptime, _probe_uptime),
        "DREAM_JOURNAL.md": summarize_doc(dream_path, _probe_dream),
        "BOARD_MEETING_MINUTES.md": summarize_doc(board_path),
        "LEADERBOARD.md": summarize_doc(lb, _probe_leaderboard) | {"candidates_found": [rel(p) for p in lb_found]},
        "PAPER_TEST_READY.md": summarize_doc(paper, _probe_paper) | {"candidates_checked": [rel(p) for p in paper_paths if p.exists()]},
    }
    # Uptime proxy fallback
    hb = load_json(OPS / "heartbeat_latest.json", default=None)
    if hb:
        out["docs"]["UPTIME_LOG.md"]["heartbeat_proxy"] = {
            "path": rel(OPS / "heartbeat_latest.json"),
            "generated_pt": hb.get("generated_pt"),
            "age_h": age_hours(OPS / "heartbeat_latest.json"),
        }

    # Agent37
    astate = load_json(AGENT37_WORK / "daemon_state" / "daemon_state.json", default={}) or {}
    aq = list((AGENT37_WORK / "queue").glob("*.json")) if (AGENT37_WORK / "queue").exists() else []
    ls = astate.get("last_status") if isinstance(astate.get("last_status"), dict) else {}
    out["agent37"] = {
        "queue_depth": len(aq),
        "daemon_status": astate.get("status"),
        "batches_dispatched": astate.get("batches_dispatched"),
        "batches_completed": astate.get("batches_completed"),
        "batches_failed": astate.get("batches_failed"),
        "balance_usd": astate.get("last_balance_usd"),
        "estimated_spent_usd": ls.get("estimated_spent_usd", astate.get("cycle_estimated_spend_usd")),
        "active_sandboxes": ls.get("active_count"),
        "state_updated_at": astate.get("updated_at"),
    }
    # DAEX
    dstate = load_json(DAEX / "daex_247_state.json", default={}) or {}
    lanes = dstate.get("lanes") or {}
    active_lanes = sum(1 for v in lanes.values() if isinstance(v, dict) and v.get("current"))
    dq = list((DAEX / "queue").glob("*.md")) if (DAEX / "queue").exists() else []
    harvest = DAEX / "outputs" / "daex247_harvest"
    harvest_files = list(harvest.glob("*.md")) if harvest.exists() else []
    newest_harvest = max(harvest_files, key=lambda p: p.stat().st_mtime) if harvest_files else None
    out["daex"] = {
        "queue_depth": len(dq),
        "lanes_total": len(lanes),
        "lanes_active": active_lanes,
        "generated": dstate.get("generated"),
        "harvest_count": len(harvest_files),
        "newest_harvest": rel(newest_harvest) if newest_harvest else None,
        "newest_harvest_age_h": age_hours(newest_harvest) if newest_harvest else None,
    }
    # Freebuff
    qinfo = load_json(QUEUE_JSON, default={}) or {}
    items = qinfo.get("items") or []
    status_counts: dict[str, int] = {}
    for it in items:
        if isinstance(it, dict):
            s = str(it.get("status") or "unknown")
            status_counts[s] = status_counts.get(s, 0) + 1
    pending = []
    if QUEUE.exists():
        for fn in sorted(os.listdir(QUEUE)):
            p = QUEUE / fn
            if not p.is_file() or fn.startswith(".") or fn.upper().startswith("README"):
                continue
            if fn.lower().endswith((".txt", ".md", ".prompt")):
                pending.append(fn)
    states: dict[str, int] = {}
    recent_running = 0
    for p in (FREEBUFF / "logs").glob("*.status.json"):
        d = load_json(p, default=None)
        if not isinstance(d, dict):
            continue
        s = str(d.get("state") or "unknown")
        states[s] = states.get(s, 0) + 1
        a = age_hours(p)
        if s == "running" and a is not None and a < 0.75:
            recent_running += 1
    ns_state = load_json(FREEBUFF / "logs" / "nonstop_daemon.state.json", default={}) or {}
    out["freebuff"] = {
        "pending_prompt_files": len(pending),
        "pending_prompt_sample": pending[:6],
        "queued_items": int(status_counts.get("queued", 0)),
        "status_counts": status_counts,
        "min_queued_target": int(qinfo.get("min_queued_target") or MIN_QUEUE_TARGET_DEFAULT),
        "queue_updated_pt": qinfo.get("updated_pt"),
        "recent_running_sessions": recent_running,
        "status_state_counts": states,
        "backoff_reason": ns_state.get("backoff_reason"),
        "last_launch_epoch": ns_state.get("last_launch"),
    }
    # Stalls / push triggers
    now = time.time()
    push = []
    fb = out["freebuff"]
    if fb["pending_prompt_files"] < fb["min_queued_target"]:
        push.append(f"Freebuff queue thin ({fb['pending_prompt_files']} < target {fb['min_queued_target']}): "
                    f"fill it with big-vision EE² directives — think 1000x, not 5-idea nibbling.")
    if out["agent37"]["queue_depth"] == 0 and (out["agent37"]["active_sandboxes"] in (0, None)):
        push.append("Agent37 Tier 2 is idle with an empty queue: feed one million-scale sweep "
                    "(keep ~$1-$3/day spend discipline).")
    if out["daex"]["lanes_active"] == 0 and out["daex"]["queue_depth"] > 0:
        push.append(f"DAEX lanes idle with {out['daex']['queue_depth']} queued tasks: push 32GB DAEX to drain.")
    if fb["recent_running_sessions"] == 0:
        push.append("No recent Freebuff sessions running (check nonstop daemon / allowance): keep the research lane nonstop.")
    # Research output stall (new md/json in freebuff_runs in last 2h)
    recent_out = 0
    try:
        for p in FREEBUFF.iterdir():
            if p.is_file() and p.suffix.lower() in (".md", ".json") and (now - p.stat().st_mtime) < 2 * 3600:
                recent_out += 1
    except Exception:
        pass
    if recent_out == 0:
        push.append("No new research output (md/json) in research/freebuff_runs/ in the last 2h: kick Devon/Sora.")
    paper_doc = out["docs"]["PAPER_TEST_READY.md"]
    if paper_doc.get("present") and ("No" in str(paper_doc.get("probe", "")) or "0 " in str(paper_doc.get("probe", ""))):
        push.append("PAPER_TEST_READY has 0 approved candidates: push Maya+Devon to convert near-misses after real-fee red-team.")
    # spend discipline (rolling 24h from state history is computed in main)
    out["push"] = push
    return out


def compute_spend_window(state: dict, agent37: dict) -> dict:
    hist = list(state.get("spend_history") or [])
    now = time.time()
    try:
        spent = float(agent37.get("estimated_spent_usd")) if agent37.get("estimated_spent_usd") is not None else None
    except Exception:
        spent = None
    if spent is not None:
        hist.append([round(now, 1), round(spent, 6)])
    hist = [h for h in hist if isinstance(h, list) and len(h) == 2 and now - float(h[0]) <= 48 * 3600]
    daily_delta = None
    if spent is not None:
        older = [h for h in hist if now - float(h[0]) <= 24 * 3600]
        if len(older) >= 2:
            daily_delta = round(spent - float(older[0][1]), 4)
    status = "unknown"
    if daily_delta is not None:
        if daily_delta > AGENT37_DAILY_MAX_USD:
            status = "over_ceiling"
        elif daily_delta < AGENT37_DAILY_MIN_USD:
            status = "below_target"
        else:
            status = "on_track"
    elif spent is not None:
        status = "first_snapshot"
    return {
        "estimated_spent_usd_cumulative": spent,
        "rolling_24h_delta_usd": daily_delta,
        "target_range_usd": [AGENT37_DAILY_MIN_USD, AGENT37_DAILY_MAX_USD],
        "discipline_status": status,
        "history": hist[-48:],
    }


# --------------------------------------------------------------------------- #
# Directive writer
# --------------------------------------------------------------------------- #
def pick_directive(state: dict) -> dict:
    bank = DIRECTIVE_BANK
    start = int(state.get("directive_cursor") or 0) % len(bank)
    recent = list(state.get("queued_directive_slugs") or [])[-6:]
    existing_names = []
    if QUEUE.exists():
        try:
            existing_names = [f for f in os.listdir(QUEUE) if f.lower().endswith((".md", ".txt", ".prompt"))]
        except Exception:
            existing_names = []
    for offset in range(len(bank)):
        cand = bank[(start + offset) % len(bank)]
        slug = cand["slug"]
        if slug in recent:
            continue
        if any(slug in fn for fn in existing_names):
            continue
        return {"item": cand, "index": (start + offset) % len(bank)}
    return {"item": bank[start], "index": start}


def render_directive(cycle: int, item: dict, live: dict, push_notes: list[str]) -> str:
    stamp = pt_compact()
    slug = item["slug"]
    title = item["title"]
    probe_lines = []
    fb = live.get("freebuff", {})
    probe_lines.append(f"- Freebuff queue: {fb.get('pending_prompt_files')} pending prompt files, "
                       f"{fb.get('queued_items')} queued items, min target {fb.get('min_queued_target')}")
    a37 = live.get("agent37", {})
    probe_lines.append(f"- Agent37: queue {a37.get('queue_depth')}, status {a37.get('daemon_status')}, "
                       f"active {a37.get('active_sandboxes')}, balance ${a37.get('balance_usd')}, "
                       f"estimated spend ${a37.get('estimated_spent_usd')}")
    daex = live.get("daex", {})
    probe_lines.append(f"- DAEX: queue {daex.get('queue_depth')}, active lanes {daex.get('lanes_active')}/"
                       f"{daex.get('lanes_total')}, harvest {daex.get('harvest_count')}")
    push_block = "\n".join(f"- PUSH: {p}" for p in push_notes) if push_notes else "- PUSH: none (all lanes fed and moving)"
    doc = f"""# 00_FBQ-CLONE-{stamp}-{slug}: {title}

**Auto-queued by:** `research/ops/blaine_clone_247.py` (Blaine-Clone cycle {cycle}, {pt_stamp()}).
**Owners:** {item['team']}.
**Blaine DNA basis:** {item['instinct']}.

## Objective / Hypothesis
{item['hypothesis']}

Test plan: {item['plan']}

### Fleet state at queue time
{chr(10).join(probe_lines)}

### Executive push from the Blaine-Clone
{push_block}
{item.get('push', '')}

## Data & Fixed Split
Data: {DATA_REFS}.

Fixed split: fixed chronological walk-forward: calibrate/train on data through 2026-12-02; evaluate on 2026-12-03..2026-12-26 ET (max_date <= 2026-12-26; Dec 27+ and Dec 28-Feb 25 holdout sealed); ET `slate_date` joins only.

## Output Artifacts
- Report: research/freebuff_runs/clone_{slug}.md
- Metrics JSON: research/freebuff_runs/clone_{slug}.json
- Per-row predictions for evaluator: research/freebuff_runs/clone_{slug}_preds.csv (delete after `frozen_evaluator.py` / `blind_recompute.py` per disk hygiene).

## Pass/Fail Gate
PASS (EDGE) only if pre-registered cells (<= 12) clear real-fee positive EV with date-clustered t >= 3.0, BH q <= 0.05, n >= 50, 95% bootstrap CI lower bound > 0, and `blind_recompute.py` exits PROMOTE_OK; otherwise NO EDGE / INCONCLUSIVE. Zero false positives: no promotion without Maya's 6-gate audit and real Blaine's explicit approval.

{HARD_LIMITS}

## Red-Team Checklist (Maya)
- [ ] Chronological split clean; no post-tip or holdout leakage (ET `slate_date` joins only).
- [ ] Exact Kalshi fee `ceil(0.07*p*(1-p)*100)/100` and RFQ/maker fill assumptions re-checked from raw quotes.
- [ ] Multiplicity controlled (pre-registered cells, BH q <= 0.05); every variant logged.
- [ ] `frozen_evaluator.py` / `blind_recompute.py` rerun before any promote; raw dumps deleted.
- [ ] Hard human boundary respected: research only, no live bets/code/DBs/external messages.
"""
    return doc


def drop_directive(state: dict, cycle: int, live: dict) -> dict:
    fb = live.get("freebuff", {})
    target = int(fb.get("min_queued_target") or MIN_QUEUE_TARGET_DEFAULT)
    pending = int(fb.get("pending_prompt_files") or 0)
    if pending >= target:
        return {"queued": False, "reason": f"queue depth allows not met (pending {pending} >= target {target})"}
    picked = pick_directive(state)
    item = picked["item"]
    slug = item["slug"]
    stamp = pt_compact()
    QUEUE.mkdir(parents=True, exist_ok=True)
    base = f"00_FBQ-CLONE-{stamp}-{slug}"
    final = QUEUE / f"{base}.md"
    n = 2
    while final.exists() or git_is_tracked(final):
        final = QUEUE / f"{base}_v{n}.md"
        n += 1
    tmp = QUEUE / f".tmp_clone_{uuid.uuid4().hex[:10]}.md"
    body = render_directive(cycle, item, live, live.get("push") or [])
    try:
        with open(tmp, "w") as f:
            f.write(body)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        # Validate default + strict harness brief before publishing
        val = []
        for flags in ([], ["--strict"]):
            r = subprocess.run([sys.executable, str(VALIDATE_BRIEF), str(tmp)] + flags,
                               capture_output=True, text=True, timeout=30)
            val.append({"flags": flags, "rc": r.returncode, "out": (r.stdout or "").strip()[:240]})
        if any(v["rc"] != 0 for v in val):
            try:
                tmp.unlink()
            except OSError:
                pass
            return {"queued": False, "reason": "validate_queue_brief failed", "validation": val, "slug": slug}
        os.replace(tmp, final)
    except Exception as e:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        return {"queued": False, "reason": f"write error: {e}"}
    return {
        "queued": True,
        "path": rel(final),
        "title": item["title"],
        "slug": slug,
        "team": item["team"],
        "index": picked["index"],
        "validation": val,
    }


# --------------------------------------------------------------------------- #
# Cycle
# --------------------------------------------------------------------------- #
def run_cycle(dry_run: bool = False) -> dict:
    state = load_json(STATE_PATH, default={}) or {}
    cycle = int(state.get("cycle_count") or 0) + 1
    tickets = live_ticket_stats()
    cashout = live_cashout_stats()
    fps = source_fingerprints(tickets)
    dna_text, dna_snapshot = build_dna(cycle, state, tickets, cashout, fps)
    live = gather_live_state()
    spend = compute_spend_window(state, live.get("agent37", {}))
    live["spend"] = spend
    if spend.get("discipline_status") == "over_ceiling":
        live["push"].append(f"Agent37 rolling 24h spend ${spend.get('rolling_24h_delta_usd')} > "
                            f"${AGENT37_DAILY_MAX_USD}/day discipline ceiling: throttle paid compute.")
    # Directional push: check if pending queue already contains big-vision keywords
    try:
        big = 0
        for fn in (live["freebuff"].get("pending_prompt_sample") or []):
            t = read_text(QUEUE / fn, max_bytes=4000).lower()
            if any(k in t for k in ("1000x", "ee²", "ee2", "million", "100,000", "million-scale")):
                big += 1
        if big == 0 and (live["freebuff"].get("pending_prompt_files") or 0) > 0:
            live["push"].append("Queued directives look too small (no 1000x/EE²/million-scale keywords): "
                                "push the fleet to think 1000x.")
    except Exception:
        pass

    directive = drop_directive(state, cycle, live) if not dry_run else {"queued": False, "reason": "dry-run"}

    dna_path_out = rel(safe_target(DNA_PATH))
    log_path_out = rel(safe_target(LOG_PATH))

    # Build executive note
    docs = live["docs"]
    def dline(name):
        d = docs.get(name, {})
        if not d.get("present"):
            return f"{name}: missing"
        return f"{name}: {d.get('path')} (age {d.get('age_h')}h, size {d.get('size')}B" + \
               (f", probe: {d.get('probe')}" if d.get("probe") else "") + ")"

    highlights = []
    highlights.append(f"DNA refreshed (cycle {cycle}): {tickets.get('ticket_rows')} settled ticket rows, "
                      f"win_rate {tickets.get('win_rate')}, net ${tickets.get('pnl_sum')}; "
                      f"cash-out today ${cashout.get('kalshi_sold_pnl')} on {cashout.get('kalshi_sold_n')} sold.")
    if directive.get("queued"):
        highlights.append(f"Queued EE² directive: {directive.get('path')} — {directive.get('title')}")
    else:
        highlights.append(f"Directive skipped: {directive.get('reason')}")
    if live.get("push"):
        highlights.append("PUSH: " + " | ".join(live["push"][:3]))
    note = f"""## Cycle {cycle} — {pt_stamp()} PT
**Morning Brief hook:** top lines for Blaine's 8:00 AM PT Morning Brief are the highlights below.

**Highlights**
{chr(10).join(f"- {h}" for h in highlights)}

**DNA update:** {dna_path_out}
**Live state (read-only):**
- {dline('UPTIME_LOG.md')}
- {dline('DREAM_JOURNAL.md')}
- {dline('BOARD_MEETING_MINUTES.md')}
- {dline('LEADERBOARD.md')}
- {dline('PAPER_TEST_READY.md')}
- Freebuff: pending prompt files={live['freebuff'].get('pending_prompt_files')}, queued items={live['freebuff'].get('queued_items')}, min_target={live['freebuff'].get('min_queued_target')}, recent_running={live['freebuff'].get('recent_running_sessions')}, backoff={live['freebuff'].get('backoff_reason')}
- Agent37: queue={live['agent37'].get('queue_depth')}, status={live['agent37'].get('daemon_status')}, active={live['agent37'].get('active_sandboxes')}, balance=${live['agent37'].get('balance_usd')}, estimated_spend=${live['agent37'].get('estimated_spent_usd')}, rolling_24h={spend.get('rolling_24h_delta_usd')} ({spend.get('discipline_status')})
- DAEX: queue={live['daex'].get('queue_depth')}, active_lanes={live['daex'].get('lanes_active')}/{live['daex'].get('lanes_total')}, harvest={live['daex'].get('harvest_count')}
**Fleet directive:** {directive.get('path') if directive.get('queued') else 'skipped: ' + str(directive.get('reason'))}
**Push:** {'; '.join(live.get('push') or []) or 'none'}
**Boundary:** research/simulation/sandboxes/bottleneck fixes only — no live bets, no live production edits, no protected DBs (:8787, master.db, pm.db, snapshots.db), no Dec 27+ holdout, no external messages; only real Blaine approves live promotions.
"""

    if not dry_run:
        DNA_PATH.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(safe_target(DNA_PATH), dna_text)
        log_header = (
            "# BLAINE_CLONE_LOG — 24/7 Blaine-CEO Clone Executive Notes\n\n"
            "Append-only executive log written by `research/ops/blaine_clone_247.py` every 3-4 hours. "
            "The latest cycle section is the executive note for real Blaine's 8:00 AM PT Morning Brief. "
            "Hard boundary: research/simulation/sandbox/bottleneck fixes only — no live bets, no live production code edits, "
            "no protected DBs (:8787, master.db, pm.db, snapshots.db), no Dec 27+ holdout, no external messages; "
            "only real Blaine approves live promotions."
        )
        append_section(LOG_PATH, log_header, note, pt_compact())
        state.update({
            "cycle_count": cycle,
            "last_cycle_pt": pt_stamp(),
            "last_cycle_epoch": round(time.time(), 1),
            "last_dna_snapshot": dna_snapshot,
            "spend_history": spend.get("history") or [],
            "last_directive": directive,
            "last_push": live.get("push") or [],
        })
        if directive.get("queued"):
            qslugs = list(state.get("queued_directive_slugs") or [])
            qslugs.append(directive.get("slug"))
            state["queued_directive_slugs"] = qslugs[-40:]
            state["directive_cursor"] = (int(directive.get("index") or 0) + 1) % len(DIRECTIVE_BANK)
            qpaths = list(state.get("queued_directive_paths") or [])
            qpaths.append(directive.get("path"))
            state["queued_directive_paths"] = qpaths[-40:]
        hist = list(state.get("history") or [])
        hist.append({
            "cycle": cycle,
            "pt": pt_stamp(),
            "directive": directive.get("path") if directive.get("queued") else None,
            "push": live.get("push") or [],
            "spend_status": spend.get("discipline_status"),
            "tickets": tickets.get("ticket_rows"),
            "pnl": tickets.get("pnl_sum"),
        })
        state["history"] = hist[-60:]
        atomic_write(STATE_PATH, json.dumps(state, indent=2))

    summary = {
        "dry_run": dry_run,
        "cycle": cycle,
        "pt": pt_stamp(),
        "dna_path": dna_path_out,
        "log_path": log_path_out,
        "directive": directive,
        "push": live.get("push"),
        "live": live,
        "tickets": {k: tickets.get(k) for k in ("ticket_rows", "wins", "losses", "win_rate", "pnl_sum", "stake_sum", "roi", "last_graded")},
        "cashout": {k: cashout.get(k) for k in ("date", "kalshi_pnl_today", "kalshi_sold_n", "kalshi_sold_pnl", "day_pnl")},
    }
    return summary


# --------------------------------------------------------------------------- #
# Main / loop
# --------------------------------------------------------------------------- #
def _handle_signal(signum, frame):
    global STOP
    STOP = True


def acquire_lock():
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    fh = open(LOCK_PATH, "a+")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fh.close()
        return None
    return fh


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Blaine-Clone 24/7 zero-Grok executive driver")
    ap.add_argument("--once", action="store_true", help="run one cycle and exit")
    ap.add_argument("--dry-run", action="store_true", help="compute and print; write nothing")
    ap.add_argument("--json", action="store_true", help="print JSON summary")
    ap.add_argument("--loop", action="store_true", help="run continuously (default when --once absent)")
    ap.add_argument("--interval-min", type=float, default=DEFAULT_INTERVAL_MIN, help="cycle interval minutes (default 210 = 3.5h)")
    ap.add_argument("--force", action="store_true", help="run immediately even if last cycle is recent")
    args = ap.parse_args(argv)

    lock_fh = None
    if not args.dry_run and not args.once:
        lock_fh = acquire_lock()
        if lock_fh is None:
            print(f"[blaine-clone] another instance holds {rel(LOCK_PATH)}; exiting")
            return 0
        PID_PATH.parent.mkdir(parents=True, exist_ok=True)
        PID_PATH.write_text(str(os.getpid()))
    if not args.once and not args.dry_run:
        signal.signal(signal.SIGTERM, _handle_signal)
        signal.signal(signal.SIGINT, _handle_signal)

    if args.once or args.dry_run:
        summary = run_cycle(dry_run=args.dry_run)
        if args.json:
            print(json.dumps(summary, indent=2, default=str))
        else:
            d = summary.get("directive") or {}
            print(f"[blaine-clone] cycle {summary['cycle']} at {summary['pt']} {'DRY-RUN' if summary['dry_run'] else 'written'}")
            print(f"  DNA: {summary['dna_path']} | log: {summary['log_path']}")
            print(f"  directive: {(d.get('path') if d.get('queued') else 'skipped: ' + str(d.get('reason')))}")
            print(f"  push: {'; '.join(summary.get('push') or []) or 'none'}")
        return 0

    # Loop mode: run immediately if due, otherwise sleep until due
    interval_s = max(60.0, float(args.interval_min) * 60.0)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[{pt_stamp()}] blaine_clone_247 loop started pid={os.getpid()} interval_min={args.interval_min}", flush=True)
    while not STOP:
        state = load_json(STATE_PATH, default={}) or {}
        last = float(state.get("last_cycle_epoch") or 0)
        now = time.time()
        due = last + interval_s
        if args.force or last == 0 or now >= due:
            try:
                summary = run_cycle(dry_run=False)
                d = summary.get("directive") or {}
                print(f"[{pt_stamp()}] cycle {summary['cycle']} ok | directive={'queued ' + str(d.get('path')) if d.get('queued') else 'skipped: ' + str(d.get('reason'))} | push={len(summary.get('push') or [])}", flush=True)
            except Exception as e:
                print(f"[{pt_stamp()}] cycle error: {type(e).__name__}: {e}", flush=True)
            args.force = False
        wait = due - time.time()
        while not STOP and wait > 0:
            time.sleep(min(30.0, wait))
            wait = due - time.time()
    if lock_fh is not None:
        try:
            lock_fh.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
