#!/usr/bin/env python3
"""Claude Architect queue auto-replenisher (GB-149).

Keeps queue.json stocked so the 8 Claude workers (drain loop + parallel workers 2..8) never sit idle.
When the number of claimable briefs (status queued or rate_limited) drops below MIN_QUEUED (16),
append briefs until claimable >= TARGET_QUEUED (24), in this order:
  1. research/claude_architect/brief_backlog.json  (hand-written prioritized backlog, consumed once each)
  2. generated follow-up waves built from the discovery catalogs (discovery/*.md headings, niche micro-stats
     catalog rows, reddit alpha catalog) plus recently completed Claude reports (execution-bridge follow-ups).
Generated briefs are strictly scoped to the 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB).
Writes queue.json atomically under the shared claim lock /tmp/claude_architect_claim.lock, the same lock
run_claude_parallel.py and run_claude_architect.py use, so it never clobbers a worker's claim.
Usage: auto_replenish.py [--loop] [--dry-run] [--status]
Never touches live DBs, never pushes git, never prints secrets.
"""
import argparse, datetime as dt, fcntl, json, os, re, sys, time
from pathlib import Path

REPO = Path("/workspace/master-betting")
BASE = REPO / "research" / "claude_architect"
QUEUE = BASE / "queue.json"
BACKLOG = BASE / "brief_backlog.json"
STATE = BASE / "auto_replenish_state.json"
LOG = BASE / "auto_replenish.log"
DISC = REPO / "research" / "discovery"
CLAIM_LOCK = Path("/tmp/claude_architect_claim.lock")
PT = dt.timezone(dt.timedelta(hours=-8))

MIN_QUEUED = int(os.environ.get("CLAUDE_MIN_QUEUED", "16"))
TARGET_QUEUED = int(os.environ.get("CLAUDE_TARGET_QUEUED", "24"))
CHECK_EVERY_S = 60
CLAIMABLE = ("queued", "rate_limited")

STANDING = (
    " Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include "
    "soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every "
    "YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a "
    "different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. "
    "Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it "
    "under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm "
    "files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print "
    "secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward "
    "splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature "
    "definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria."
)

OFF_SCOPE = re.compile(r"soccer|tennis|\bufc\b|\bmma\b|darts|cricket|golf|esports", re.I)

# Rotating lenses applied to catalog topics to create distinct, concrete follow-up briefs.
LENSES = [
    ("Walk-Forward Validation", "research",
     "Run a chronological walk-forward validation of this topic using files on disk (parquet/CSV/JSON/markdown only). Measure "
     "whether it improves realized hit rate and calibration of 90%+ legs, protected floors, NO ceilings and tail-total boosters. "
     "Report bucket tables, sample sizes and a promote/reject verdict."),
    ("Implementation Prototype", "implementation",
     "Write a working prototype (saved beside the report) that computes the features or logic for this topic from data on disk, "
     "with unit-test examples and a shadow-output schema that the parlay builder, Dabble 16-leg builder and pre-bet audit can read."),
    ("Leg-Selection Rules", "architecture",
     "Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and "
     "Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples."),
    ("Failure-Mode and Post-Mortem Review", "audit",
     "Review settled tickets and graded legs in JSONL/CSV postmortem files for failures connected to this topic. Build two-sided "
     "counterfactuals (missed legs and passed winners) and identify fixes that would have raised ticket hit rates."),
    ("Cross-Sport Transfer", "research",
     "Test whether the idea behind this topic transfers across the 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). For each sport "
     "state the analog, data availability, expected effect on leg hit probability, and a test plan."),
    ("Live and Sharp-Market Integration", "architecture",
     "Specify how this topic combines with live sharp-book steam and injury news from The Odds API 5M feed and live in-game state: "
     "timing, staleness checks, and how it gates or boosts legs before placement."),
]

def now_pt():
    return dt.datetime.now(PT).isoformat(timespec="seconds")

def log(msg):
    line = f"[{dt.datetime.now(PT).strftime('%Y-%m-%d %H:%M:%S PT')}] {msg}"
    try:
        with open(LOG, "a") as f:
            f.write(line + "\n")
    except Exception:
        pass
    print(line, flush=True)

def slug(s, n=60):
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return s[:n].strip("_") or "brief"

def write_json_atomic(path: Path, obj):
    tmp = path.with_name(f"{path.name}.r{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n")
    os.replace(tmp, path)

def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"backlog_consumed": [], "catalog_cursor": 0, "generated_keys": [], "waves": 0}

def next_num(items):
    mx = 0
    for it in items:
        m = re.match(r"CLA-(\d+)$", str(it.get("id", "")))
        if m:
            mx = max(mx, int(m.group(1)))
    return mx + 1

def catalog_topics():
    """Collect candidate topics from discovery catalogs and recent Claude reports."""
    topics = []
    cat = DISC / "niche_micro_stats_catalog.md"
    if cat.exists():
        for line in cat.read_text(errors="ignore").splitlines():
            m = re.match(r"\|\s*([A-Z]+-\d+)\s*\|\s*([^|]+?)\s*\|", line)
            if m:
                topics.append({"key": f"niche:{m.group(1)}", "topic": m.group(2).strip(),
                               "inputs": ["research/discovery/niche_micro_stats_catalog.md"]})
    for name in ["all_sport_booster_universe.md", "2026-12-26_discovery.md", "2026-12-24_discovery.md",
                 "external_models_gap_audit_2026-12-23.md", "reddit_alpha/catalog.md"]:
        p = DISC / name
        if not p.exists():
            continue
        for line in p.read_text(errors="ignore").splitlines():
            m = re.match(r"#{2,3}\s+(.*\S)\s*$", line)
            if m:
                h = re.sub(r"[*_\`]", "", m.group(1)).strip()
                if len(h) < 6 or OFF_SCOPE.search(h):
                    continue
                topics.append({"key": f"disc:{name}:{slug(h)}", "topic": h,
                               "inputs": [f"research/discovery/{name}"]})
    reps = sorted((BASE / "reports").glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:24]
    for p in reps:
        title = p.stem
        try:
            for line in p.read_text(errors="ignore").splitlines()[:15]:
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
        except Exception:
            pass
        if OFF_SCOPE.search(title):
            continue
        topics.append({"key": f"report:{p.stem.lower()}", "topic": f"Follow-through on report: {title}",
                       "inputs": [str(p.relative_to(REPO))]})
    # stable de-dup
    seen, out = set(), []
    for t in topics:
        if t["key"] not in seen:
            seen.add(t["key"])
            out.append(t)
    return out

def make_generated(topic, lens_idx, num):
    lens_name, kind, lens_brief = LENSES[lens_idx % len(LENSES)]
    cid = f"CLA-{num:03d}"
    title = f"{lens_name}: {topic['topic']}"[:180]
    brief = (f"Topic: {topic['topic']}. {lens_brief} Prioritize impact on winning each parlay leg: protected star floors, "
             f"right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier "
             f"efficiency, and pre-bet/post-mortem auditing." + STANDING)
    return {
        "id": cid, "priority": 3, "kind": kind, "status": "queued", "title": title,
        "report": f"research/claude_architect/reports/{cid.lower()}_{slug(title)}.md",
        "model": "fable", "effort": "xhigh", "max_turns": 75, "added_pt": now_pt(),
        "inputs": topic["inputs"], "brief": brief, "source": "auto_replenish:generated",
        "gen_key": f"{topic['key']}|{lens_idx % len(LENSES)}",
    }



# CB-6 (Dec 30 2026): reversible pause gate for plan-billed Claude CLI work.
# While research/claude_architect/CLAUDE_CLI_PAUSE.json exists with "paused": true and now < until_epoch,
# this process does not claim or start any brief. Delete the file (or set paused=false) to resume.
def cb6_cli_paused() -> bool:
    import json as _j, time as _t
    try:
        p = Path("/workspace/master-betting/research/claude_architect/CLAUDE_CLI_PAUSE.json")
        if not p.exists():
            return False
        d = _j.loads(p.read_text())
        if not d.get("paused", False):
            return False
        until = d.get("until_epoch")
        return until is None or _t.time() < float(until)
    except Exception:
        return False

def replenish(dry_run=False, verbose=True):
    if cb6_cli_paused() and not dry_run:
        if verbose:
            log("CB-6 pause active (CLAUDE_CLI_PAUSE.json); not refilling Claude queue")
        return
    with open(CLAIM_LOCK, "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        q = json.loads(QUEUE.read_text())
        items = q["items"]
        queued = sum(1 for x in items if x.get("status") in CLAIMABLE)
        in_prog = sum(1 for x in items if x.get("status") in ("in_progress", "running"))
        if queued >= MIN_QUEUED:
            if verbose:
                log(f"ok queued={queued} in_prog={in_prog} (>= {MIN_QUEUED}); no refill needed")
            return {"queued_before": queued, "added": [], "queued_after": queued}
        st = load_state()
        existing_ids = {x.get("id") for x in items}
        existing_titles = {str(x.get("title", "")).strip().lower() for x in items}
        need = TARGET_QUEUED - queued
        added = []
        num = next_num(items)

        # 1. hand-written backlog
        try:
            backlog = json.loads(BACKLOG.read_text()).get("items", [])
        except Exception:
            backlog = []
        for b in backlog:
            if len(added) >= need:
                break
            key = b.get("key") or b.get("title")
            if key in st["backlog_consumed"] or str(b.get("title", "")).strip().lower() in existing_titles:
                if key not in st["backlog_consumed"]:
                    st["backlog_consumed"].append(key)
                continue
            cid = f"CLA-{num:03d}"; num += 1
            it = dict(b)
            it.pop("key", None)
            it.update({"id": cid, "status": "queued", "added_pt": now_pt(),
                       "report": f"research/claude_architect/reports/{cid.lower()}_{slug(b['title'])}.md",
                       "source": "auto_replenish:backlog"})
            it.setdefault("model", "fable"); it.setdefault("effort", "xhigh"); it.setdefault("max_turns", 75)
            it.setdefault("priority", 2)
            if STANDING.strip() not in it.get("brief", ""):
                it["brief"] = it.get("brief", "") + STANDING
            added.append(it); existing_titles.add(b["title"].strip().lower()); st["backlog_consumed"].append(key)

        # 2. generated waves from catalogs
        topics = catalog_topics()
        gen_keys = set(st.get("generated_keys", []))
        guard = 0
        while len(added) < need and topics and guard < 10000:
            guard += 1
            cursor = st.get("catalog_cursor", 0)
            lens_idx = cursor // len(topics)
            topic = topics[cursor % len(topics)]
            st["catalog_cursor"] = cursor + 1
            gk = f"{topic['key']}|{lens_idx % len(LENSES)}"
            if lens_idx >= len(LENSES) * 3:
                # after many cycles, vary by wave number so titles stay unique
                gk = f"{gk}|{lens_idx}"
            if gk in gen_keys:
                continue
            cand = make_generated(topic, lens_idx, num)
            if lens_idx >= len(LENSES):
                cand["title"] = f"{cand['title']} (pass {lens_idx // len(LENSES) + 1})"
                cand["brief"] = (f"Follow-up pass {lens_idx // len(LENSES) + 1}: build on any earlier report on this topic, "
                                 "do not repeat it, and extend it with new data or tests. ") + cand["brief"]
            if cand["title"].strip().lower() in existing_titles:
                continue
            gen_keys.add(gk); st.setdefault("generated_keys", []).append(gk)
            num += 1
            added.append(cand); existing_titles.add(cand["title"].strip().lower())

        if added:
            # Claude remains an LLM lane; only its heavy compute follows CoS-111.
            import subprocess
            try:
                p = subprocess.run([sys.executable, "-S", str(REPO / "research/runpod_gpu/runpod_budget.py"), "route"],
                                   capture_output=True, text=True, timeout=45)
                provider = p.stdout.strip() if p.returncode == 0 and p.stdout.strip() in ("runpod", "agent37") else "agent37"
            except Exception:
                provider = "agent37"
            route_note = (
                f" Heavy-compute routing (Dec 29 2026, 11:23 PM PT): Runpod first until its usage/credit is exhausted, "
                f"then Agent37 only. Current provider: {provider}. Use "
                "bash /workspace/master-betting/research/model_researcher/cos108_offload.sh submit "
                "for heavy compute only where this brief's existing permissions allow it; never run heavy compute locally."
            )
            for it in added:
                it["brief"] = it.get("brief", "") + route_note
                it["compute_provider"] = provider
        if added and not dry_run:
            items.extend(added)
            q["updated_pt"] = now_pt()
            write_json_atomic(QUEUE, q)
            st["waves"] = st.get("waves", 0) + 1
            st["last_refill_pt"] = now_pt()
            write_json_atomic(STATE, st)
        ids = [a["id"] for a in added]
        srcs = {}
        for a in added:
            srcs[a["source"]] = srcs.get(a["source"], 0) + 1
        log(f"{'DRY ' if dry_run else ''}refill: queued_before={queued} in_prog={in_prog} added={len(added)} "
            f"queued_after={queued + len(added)} sources={srcs} ids={ids}")
        return {"queued_before": queued, "added": ids, "queued_after": queued + len(added)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    if a.status:
        q = json.loads(QUEUE.read_text())
        from collections import Counter
        print(Counter(x.get("status") for x in q["items"]), "topics", len(catalog_topics()))
        return
    if not a.loop:
        replenish(dry_run=a.dry_run)
        return
    log(f"auto-replenisher loop started (min_queued={MIN_QUEUED}, target={TARGET_QUEUED})")
    while True:
        try:
            replenish(verbose=False)
        except Exception as e:
            log(f"replenish error: {e}")
        time.sleep(CHECK_EVERY_S)

if __name__ == "__main__":
    main()
