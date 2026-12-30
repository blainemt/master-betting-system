#!/usr/bin/env python3
"""GB-174: zero-Grok dispatcher for paused LLM research/coordination routines.

One lightweight stdlib loop. On Pacific-time cadences it writes research briefs into the
EXISTING non-Grok queues, which the existing workers then execute:
  * Claude Architect queue  research/claude_architect/queue.json  (8 parallel Claude workers + drain loop)
    appended under the shared claim lock /tmp/claude_architect_claim.lock, ids LLMR-* (auto_replenish
    only counts CLA-NNN ids, so numbering is unaffected).
  * Freebuff/OpenCode queue research/freebuff_runs/queue/00_LLMR-*.md (claimed by Freebuff nonstop
    daemon or OpenCode daemon via atomic rename into queue/launched/).
It never launches an LLM itself, never places bets, never edits live model code, never sends messages,
never opens any SQLite database (protected or otherwise), never prints secrets, never pushes git.

Usage:
  llm_routine_dispatcher.py --loop            # 24/7 (under supervisor.sh)
  llm_routine_dispatcher.py --once [--dry-run]
  llm_routine_dispatcher.py --status
  llm_routine_dispatcher.py --smoke           # isolated temp-dir enqueue test, touches no real queue
"""
import argparse, datetime as dt, fcntl, json, os, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    import claude_failover
except Exception:  # failover module missing: behave like GB-174
    claude_failover = None
try:
    import progress_tracker
except Exception:
    progress_tracker = None
PROGRESS_EVERY_S = 600
_last_progress = 0.0

REPO = Path("/workspace/master-betting")
BASE = REPO / "research" / "ops" / "llm_routine_dispatcher"
STATE = BASE / "state.json"
LOG = BASE / "dispatcher.log"
HEARTBEAT = BASE / "heartbeat.json"
LEDGER = BASE / "dispatch_ledger.jsonl"
CLA_QUEUE = REPO / "research" / "claude_architect" / "queue.json"
CLA_LOCK = Path("/tmp/claude_architect_claim.lock")
FB_QUEUE = REPO / "research" / "freebuff_runs" / "queue"
FB_LAUNCHED = FB_QUEUE / "launched"
PT = dt.timezone(dt.timedelta(hours=-8))
POLL_S = 60
MEM_FLOOR_MIB = 3072
MAX_PENDING_LLMR_CLAUDE = 4   # don't pile routine briefs on top of each other
MAX_PENDING_LLMR_FB = 3
CATCHUP_HOURS = 14           # a missed slot is still dispatched if less than this late

GUARD = (
    "HARD RULES (non-negotiable): research / analysis / prep / coordination ONLY. Never place, create, accept or "
    "modify any live Kalshi order, RFQ or Dabble slip. Never edit live model or production code (game_model.py, "
    "picks.py, placers, recorders). Never send any external message. Never open, read, copy or query data/master.db, "
    "data/pm.db, data/snapshots.db, any -wal/-shm file, or the app on port 8787; do not open any SQLite database at "
    "all. Use only derived files on disk (markdown, JSON, CSV, parquet, logs). Never read credential files, print "
    "environment variables or secrets. Never restart or kill processes. Never git push or commit. Evaluation data "
    "must be dated on or before 2026-12-26 for any backtest; later dates are forward/holdout and may be described "
    "only from already-written grading reports. Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Protected Picks stay on "
    "for Kalshi parlays; Dabble slips are exactly 16 legs. Stakes in dollars. Nothing here goes live without Blaine's "
    "explicit yes. Include near-miss lines and the inverse side of each line (a line that barely hit means the "
    "opposite side would have easily hit). Flag anything that looks like a false positive rather than trusting it. Never raise disk, storage, or plumbing issues with Blaine; record them only in internal logs. Decide autonomously and do not ask Blaine questions. Do not use Codex. Express money in plain dollars, never betting units."
)

ROUTINE_PERSONALITIES = {
    "overnight_improvement": (
        "\n"
        "PERSONALITY: The Coroner — unflinching truth-teller; every loss becomes a fix.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
    "nightly_instruction_review": (
        "\n"
        "PERSONALITY: The Archivist — precise and faithful; keeps original instructions exact and never loses them.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
    "edge_research": (
        "\n"
        "PERSONALITY: The Hunter — curious, hungry, always stalking the next real edge.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
    "chief_of_staff_sweep": (
        "\n"
        "PERSONALITY: The Sergeant — organized, relentless on follow-through; nothing falls through the cracks.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
    "web_research": (
        "\n"
        "PERSONALITY: The Explorer — endlessly curious; brings back testable ideas and separates source claims from inference.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
    "top_bets_prep": (
        "\n"
        "PERSONALITY: The Sniper/Closer — fast, precise and disciplined; prepares only clean, verified tickets.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
    "bet_check_10am": (
        "\n"
        "PERSONALITY: The Inspector — skeptical rigor; nothing flies that has not been checked twice.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
    "strategy_lab": (
        "\n"
        "PERSONALITY: The Workforce/Scientist — tireless, rigorous, ships tested edges.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
    "dabble16_prep": (
        "\n"
        "PERSONALITY: The Specialist — sharp board reader who builds 16-leg slips that hit.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
    ),
}

ROUTINES = [
    dict(key="overnight_improvement", name="Overnight improvement", lane="claude", times=["01:30"], priority=2,
         inputs=["research/daily_grading_2026-12-28", "research/forward_tracker", "research/dreamer/DREAM_JOURNAL.md",
                 "research/claude_architect/reports", "research/freebuff_runs/MASTER_FINDINGS.md"],
         brief="Overnight improvement pass. Review the latest grading and forward-tracker reports, recent Claude Architect "
               "and Freebuff findings, and the dreamer journal. Identify the top leg-level failure modes from the most "
               "recent settled slates (which legs missed, by how much, and why), plus near misses and inverse lines. "
               "Propose 5-10 concrete, falsifiable improvements to leg selection, calibration or vetoes, each with the "
               "exact test, data files, and pass/fail criterion (forward t-stat >= 3.0, paper test on single contracts "
               "first). Rank them by expected gain in parlay leg hit rate. Do not run heavy jobs; specify them."),
    dict(key="nightly_instruction_review", name="Nightly instruction review", lane="claude", times=["03:00"], priority=2,
         inputs=["BLAINE_STANDING_ORDERS.md", "CLAUDE_TWIN_RUNBOOK.md", "research/chief_of_staff/OPEN_ITEMS.md",
                 "research/ops/INSTRUCTION_AUDIT_2026-11-25.md", "research/dreamer/BLAINE_CLONE_LOG.md"],
         brief="Nightly instruction review. Compare Blaine's standing orders and runbook against what the research fleet "
               "actually did in the last 24 hours (logs, STATUS files, reports, open items). List contradictions, stale "
               "or duplicated instructions, instructions that caused stalls, and missing guardrails. For each, quote the "
               "instruction, cite the evidence file, and propose exact replacement wording. Output is a proposal list "
               "only; do not edit any instruction file."),
    dict(key="edge_research", name="Edge research", lane="freebuff", times=["06:15", "15:15"], priority=2,
         inputs=["research/edge_scout/LEADERBOARD.md", "research/alpha_scanner/ALPHA_DIGEST.md",
                 "research/freebuff_runs/MASTER_FINDINGS.md", "research/claude_architect/reports"],
         brief="Edge research cycle. Using the edge-scout leaderboard, alpha-scanner digest, and recent findings, find "
               "new or under-tested edges that raise the hit probability of individual parlay legs (safe floors, "
               "protected props, winning-side alternates, extreme tail totals) across the 6 core sports and periods "
               "(1Q/1H/full). Check the inverse/mirror of each idea. For each candidate give the mechanism, the data "
               "needed, a leak-free walk-forward test design, and a kill/nominate verdict if evidence already exists. "
               "Record every variant considered for the multiple-testing ledger. Write the report as markdown."),
    dict(key="chief_of_staff_sweep", name="Chief of Staff sweep", lane="claude", times=["07:00", "13:00", "19:00"], priority=2,
         inputs=["research/chief_of_staff/OPEN_ITEMS.md", "research/chief_of_staff/STATE.md",
                 "research/chief_of_staff/TEAM_CHARTER.md", "research/ops/llm_routine_dispatcher/dispatch_ledger.jsonl"],
         brief="Chief of Staff sweep. Read every research/*/STATUS.md (3 lines each), chief_of_staff OPEN_ITEMS/STATE, "
               "and the dispatcher ledger. Check heartbeats/mtimes of the 24/7 loops (file mtimes only). Produce: "
               "(1) what is running vs stalled, (2) bottlenecks and the proactive fix for each, (3) open items that "
               "need Blaine's decision, (4) duplicate or conflicting work across workers. Coordination notes only; do "
               "not message anyone, restart anything, or change files outside your report."),
    dict(key="web_research", name="Web research", lane="freebuff", times=["08:30", "20:30"], priority=2,
         inputs=["research/alpha_scanner/ALPHA_DIGEST.md", "research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md",
                 "research/alpha_scanner/hidden_sharp_candidates", "research/discovery/reddit_alpha",
                 "research/discovery/sharp_traders"],
         brief="Web research synthesis. The deterministic crawlers (alpha scanner, hidden-sharp crawler, Reddit alpha "
               "harvest, sharp-trader monitor) already collect web/Reddit/X material into the input files. Synthesize "
               "the newest material since the previous web-research report: new tools, sharp bettors with small "
               "followings, methods, and podcast/video insights. If you have web access, you may also search the public "
               "web for sports-betting research (sports only). Turn each useful find into a testable leg-hit-rate "
               "hypothesis with a source link, and discard hype. Write the report as markdown."),
    dict(key="top_bets_prep", name="Top bets prep/analysis", lane="claude", times=["09:00"], priority=1,
         inputs=["research/live_snipe", "research/forward_tracker", "research/edge_scout/LEADERBOARD.md",
                 "research/alpha_scanner/ALPHA_DIGEST.md"],
         brief="Top bets prep and analysis (PREP ONLY, no placement). Build today's research shortlist of the "
               "highest-hit-probability candidate legs for Kalshi protected parlays across the 50x/100x/250x/500x/1000x "
               "tiers: anchor winning-side YES legs, safe *PROT YES player floors, and vetted independent tail-total "
               "boosters. Use the latest derived pregame files on disk (for example research/live_snipe/dec28_* pools, "
               "forward-tracker reports). For each candidate leg give sport, game, market, side, line, estimated hit "
               "probability with its basis, injury/lineup caveats, and correlation notes. Mark the list DRAFT - requires "
               "Blaine's request before any bet. Also list legs to avoid and why."),
    dict(key="bet_check_10am", name="10 AM PT bet check", lane="claude", times=["10:00"], priority=1,
         inputs=["research/forward_tracker", "research/risk_bankroll/audit_local.jsonl",
                 "research/data_guardian/freshness_local.jsonl", "research/live_tracker"],
         brief="10 AM PT read-only bet check. From derived files only (forward-tracker reports, risk/bankroll audit "
               "log, data-guardian freshness log, live-tracker outputs, grading reports), summarize: status of recent "
               "tickets and legs as recorded in those files, exposure in dollars if recorded, data freshness (which "
               "feeds are stale and since when), and any anomalies or grading gaps. Do not query any account, API, or "
               "database, and do not change anything. If a fact is not in the derived files, say it is unavailable."),
    dict(key="strategy_lab", name="Strategy Lab", lane="freebuff", times=["11:30"], priority=2,
         inputs=["research/strategy_lab", "research/freebuff_runs/MASTER_FINDINGS.md", "research/claude_architect/reports"],
         brief="Strategy Lab cycle. Review recent strategy_lab experiments (SLQ/exp results) and findings. Choose the "
               "2-4 most promising untested or inconclusive parlay-construction strategies (leg count, tier mix, "
               "correlation limits, anchor/booster mix, near-miss and inverse-line filters). Where data files allow, run "
               "a small leak-free walk-forward comparison on derived parquet/CSV files with dates <= 2026-12-26; "
               "otherwise write the exact experiment spec. Report hit rate, calibration, sample size, and a "
               "kill/nominate verdict per strategy, and count variants for the multiple-testing ledger."),
    dict(key="dabble16_prep", name="Dabble 16 prep", lane="claude", times=["14:45"], priority=1,
         inputs=["research/dabble16_daily", "research/strategy_lab", "research/forward_tracker", "scripts/nhl_goalie_pretip.py"],
         brief="Dabble 16-leg draft prep (DRAFT ONLY; Blaine places Dabble slips himself). Draft exactly 16 legs with the "
               "highest joint hit probability, diversified across games. On NHL slates this runs after the ~2:30 PM PT "
               "goalie/injury reports: check the latest NHL goalie/injury information available in derived files on disk "
               "and drop or flag any NHL leg whose goalie is unconfirmed. For each leg give sport, game, player/market, "
               "line, side, hit-probability basis, and risk notes; list alternates. Mark DRAFT."),
]

def now():
    return dt.datetime.now(PT)

def log(msg):
    BASE.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(f"[{now():%Y-%m-%d %H:%M:%S} PT] {msg}\n")

def mem_avail_mib():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024
    return 0.0

def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"done": {}}

def save_state(s):
    # keep 14 days
    cutoff = (now() - dt.timedelta(days=14)).strftime("%Y-%m-%d")
    s["done"] = {k: v for k, v in s.get("done", {}).items() if k.split("|")[1] >= cutoff}
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1))
    os.replace(tmp, STATE)

def claude_pending_llmr(items):
    return [x for x in items if str(x.get("id", "")).startswith("LLMR-")
            and x.get("status") in ("queued", "rate_limited", "in_progress", "running")]

def fb_pending_llmr():
    return [p.name for p in FB_QUEUE.glob("00_LLMR-*") if p.is_file()]

def routine_pending(routine, items):
    tag = routine["key"]
    if routine["lane"] == "claude":
        return any(x.get("routine") == tag for x in claude_pending_llmr(items))
    return any(tag in n for n in fb_pending_llmr())

def read_claude_items():
    return json.loads(CLA_QUEUE.read_text())

def enqueue_claude(routine, slot_id, day, dry):
    stamp = day.replace("-", "")
    cid = f"LLMR-{routine['key']}-{stamp}-{slot_id}"
    report = f"research/claude_architect/reports/{cid.lower()}.md"
    item = {
        "id": cid, "priority": routine["priority"], "kind": "routine", "status": "queued",
        "title": f"[Paused-routine offload] {routine['name']} {day} {slot_id} PT",
        "report": report, "model": "opus", "effort": "high", "max_turns": 60,
        "inputs": routine["inputs"],
        "brief": routine["brief"] + "\n" + ROUTINE_PERSONALITIES.get(routine["key"], "") + "\n" + GUARD + f"\n\nWrite the report to {report}.",
        "source": "llm_routine_dispatcher", "routine": routine["key"],
        "added_pt": now().isoformat(timespec="seconds"),
    }
    if dry:
        return cid, "dry_run"
    with open(CLA_LOCK, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        q = read_claude_items()
        if any(x.get("id") == cid for x in q["items"]):
            return cid, "exists"
        if len(claude_pending_llmr(q["items"])) >= MAX_PENDING_LLMR_CLAUDE:
            return cid, "deferred_backlog"
        q["items"].append(item)
        q["updated_pt"] = now().isoformat(timespec="seconds")
        tmp = CLA_QUEUE.with_name(f"queue.json.llmr{os.getpid()}.tmp")
        tmp.write_text(json.dumps(q, indent=2) + "\n")
        os.replace(tmp, CLA_QUEUE)
    return cid, "queued"

def enqueue_freebuff(routine, slot_id, day, dry):
    stamp = day.replace("-", "")
    fname = f"00_LLMR-{routine['key']}-{stamp}-{slot_id}.md"
    dest = FB_QUEUE / fname
    text = (f"# [Paused-routine offload] {routine['name']} - {day} {slot_id} PT\n\n{routine['brief']}\n\n"
            "Reference inputs (read-only):\n" + "\n".join(f"- {p}" for p in routine["inputs"]) +
            f"\n{ROUTINE_PERSONALITIES.get(routine['key'], '')}\n{GUARD}\n\nDeliverable: write your markdown report to "
            f"research/ops/llm_routine_dispatcher/reports/{fname}\n")
    if dry:
        return fname, "dry_run"
    if dest.exists() or list(FB_LAUNCHED.glob(f"*{fname}")):
        return fname, "exists"
    if len(fb_pending_llmr()) >= MAX_PENDING_LLMR_FB:
        return fname, "deferred_backlog"
    (BASE / "reports").mkdir(parents=True, exist_ok=True)
    tmp = FB_QUEUE / f".{fname}.tmp"
    tmp.write_text(text)
    os.replace(tmp, dest)
    return fname, "queued"

def due_slots(n):
    out = []
    for r in ROUTINES:
        for t in r["times"]:
            hh, mm = map(int, t.split(":"))
            for d in (n.date(),):  # catch up today's missed slots only
                sched = dt.datetime.combine(d, dt.time(hh, mm), PT)
                late_h = (n - sched).total_seconds() / 3600
                if 0 <= late_h <= CATCHUP_HOURS:
                    out.append((sched, r, t.replace(":", "")))
    out.sort(key=lambda x: x[0])
    return out

_claude_health_cache = {"t": 0.0, "v": None}


def claude_health_cached():
    if claude_failover is None:
        return None
    if time.time() - _claude_health_cache["t"] > 50:
        try:
            _claude_health_cache["v"] = claude_failover.claude_health()
        except Exception as e:
            log(f"claude health probe error: {type(e).__name__}: {e}")
            _claude_health_cache["v"] = None
        _claude_health_cache["t"] = time.time()
    return _claude_health_cache["v"]


def route_claude_routine_failover(routine, slot_id, day, dry):
    """Claude unavailable: send a Claude-lane routine brief straight to the next healthy tier."""
    stamp = day.replace("-", "")
    cid = f"LLMR-{routine['key']}-{stamp}-{slot_id}"
    item = {"id": cid, "title": f"[Paused-routine offload] {routine['name']} {day} {slot_id} PT",
            "inputs": routine["inputs"], "brief": routine["brief"] + "\n" + ROUTINE_PERSONALITIES.get(routine["key"], "") + "\n" + GUARD}
    try:
        health = {"freebuff": claude_failover.freebuff_health(), "daex": claude_failover.daex_health(),
                  "deepseek": claude_failover.deepseek_health()}
        tier = claude_failover.choose_tier(health)
        if tier is None:
            return cid, "deferred_no_healthy_tier", "none"
        fname, res = claude_failover.deliver(item, tier, dry)
        return fname, res, f"failover_{tier}"
    except Exception as e:
        log(f"failover routing error: {type(e).__name__}: {e}")
        return cid, "deferred_failover_error", "none"


def run_failover_and_progress(dry=False):
    global _last_progress
    out = []
    if claude_failover is not None:
        try:
            s = claude_failover.run_failover(dry=dry, log=log)
            out += s.get("actions", [])
        except Exception as e:
            log(f"failover error: {type(e).__name__}: {e}")
    if progress_tracker is not None and not dry and time.time() - _last_progress >= PROGRESS_EVERY_S:
        _last_progress = time.time()
        try:
            t, lanes = progress_tracker.evaluate()
            progress_tracker.write(t, lanes, out + progress_tracker.heal(lanes))
        except Exception as e:
            log(f"progress tracker error: {type(e).__name__}: {e}")
    return out


def cycle(dry=False):
    BASE.mkdir(parents=True, exist_ok=True)
    n = now()
    s = load_state()
    actions = []
    mem = mem_avail_mib()
    items = read_claude_items()["items"]
    for sched, r, slot in due_slots(n):
        day = sched.strftime("%Y-%m-%d")
        key = f"{r['key']}|{day}|{slot}"
        if key in s["done"]:
            continue
        if routine_pending(r, items):
            actions.append(f"{key} wait_prev_pending")
            continue
        lane_used = r["lane"]
        if r["lane"] == "claude":
            ch = claude_health_cached()
            if ch is not None and not ch["available"]:
                ident, res, lane_used = route_claude_routine_failover(r, slot, day, dry)
            else:
                ident, res = enqueue_claude(r, slot, day, dry)
        else:
            ident, res = enqueue_freebuff(r, slot, day, dry)
        actions.append(f"{key} -> {lane_used}:{ident} {res}")
        if res in ("queued", "exists") and not dry:
            s["done"][key] = {"at": n.isoformat(timespec="seconds"), "lane": lane_used, "job": ident, "result": res}
            with open(LEDGER, "a") as f:
                f.write(json.dumps({"at": n.isoformat(timespec="seconds"), "slot": key, "lane": lane_used,
                                    "job": ident, "result": res}) + "\n")
            if r["lane"] == "claude":
                items = read_claude_items()["items"]
    if not dry:
        save_state(s)
        HEARTBEAT.write_text(json.dumps({"at": n.isoformat(timespec="seconds"), "pid": os.getpid(),
                                         "mem_avail_mib": round(mem), "last_actions": actions[-10:]}) + "\n")
    actions += ["failover: " + a for a in run_failover_and_progress(dry)]
    for a in actions:
        log(("DRY " if dry else "") + a)
    return actions

def status():
    s = load_state()
    hb = json.loads(HEARTBEAT.read_text()) if HEARTBEAT.exists() else {}
    items = read_claude_items()["items"]
    llmr = [{k: x.get(k) for k in ("id", "status", "worker_id", "completed_pt")} for x in items
            if str(x.get("id", "")).startswith("LLMR-")]
    fb = {"pending": fb_pending_llmr(),
          "launched": sorted(p.name for p in FB_LAUNCHED.glob("*LLMR-*") if not p.name.endswith(".claim.json"))}
    print(json.dumps({"heartbeat": hb, "done": s.get("done", {}), "claude_llmr": llmr, "freebuff_llmr": fb}, indent=1))

def smoke():
    """Isolated test: enqueue logic against temp copies; real queues untouched."""
    global CLA_QUEUE, FB_QUEUE, FB_LAUNCHED, BASE, STATE, LOG, HEARTBEAT, LEDGER
    real = (CLA_QUEUE, FB_QUEUE)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        CLA_QUEUE = td / "queue.json"
        CLA_QUEUE.write_text(json.dumps({"version": 1, "items": []}))
        FB_QUEUE = td / "fbq"; FB_QUEUE.mkdir()
        FB_LAUNCHED = FB_QUEUE / "launched"; FB_LAUNCHED.mkdir()
        BASE = td / "base"; STATE = BASE / "state.json"; LOG = BASE / "dispatcher.log"
        HEARTBEAT = BASE / "heartbeat.json"; LEDGER = BASE / "dispatch_ledger.jsonl"
        r_c = next(r for r in ROUTINES if r["lane"] == "claude"); r_f = next(r for r in ROUTINES if r["lane"] == "freebuff")
        a = enqueue_claude(r_c, "0130", "2026-12-28", False)
        b = enqueue_claude(r_c, "0130", "2026-12-28", False)
        c = enqueue_freebuff(r_f, "0615", "2026-12-28", False)
        d = enqueue_freebuff(r_f, "0615", "2026-12-28", False)
        q = json.loads(CLA_QUEUE.read_text())["items"]
        pend_c = routine_pending(r_c, q); pend_f = routine_pending(r_f, q)
        slots = [(s.strftime("%m-%d %H:%M"), r["key"]) for s, r, _ in due_slots(now())]
        ok = (a[1] == "queued" and b[1] == "exists" and c[1] == "queued" and d[1] == "exists"
              and len(q) == 1 and pend_c and pend_f and json.loads(CLA_QUEUE.read_text())["items"][0]["id"].startswith("LLMR-"))
        print(json.dumps({"smoke_ok": ok, "claude": [a, b], "freebuff": [c, d], "due_now": slots}))
    assert real[0].exists()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()
    if a.smoke:
        return smoke()
    if a.status:
        return status()
    if a.loop:
        BASE.mkdir(parents=True, exist_ok=True)
        lockf = open(BASE / "dispatcher.lock", "w")
        try:
            fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("another dispatcher holds the lock; exiting")
            return
        (BASE / "dispatcher.pid").write_text(str(os.getpid()))
        log(f"dispatcher start pid={os.getpid()}")
        while True:
            try:
                cycle(False)
            except Exception as e:
                log(f"cycle error: {type(e).__name__}: {e}")
            time.sleep(POLL_S)
    else:
        for x in cycle(a.dry_run):
            print(x)

if __name__ == "__main__":
    main()
