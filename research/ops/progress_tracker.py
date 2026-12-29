#!/usr/bin/env python3
"""GB-177 real-progress watchdog: measures actual research OUTPUT velocity (not PID liveness).

For each lane it counts real artifacts (reports, completed jobs, hypothesis tests, ledger updates,
captures/grades) written in rolling 1h / 6h / 24h windows and since midnight PT, checks whether the
lane's process is alive, and whether work is waiting. A lane that is alive but produced zero real
artifacts for > 90 min while work is waiting is flagged ZOMBIE_ALIVE. For LLM queues the failover
module (claude_failover.py) is invoked to reroute stuck briefs.

Writes research/ops/PROGRESS_VELOCITY.json and research/ops/PROGRESS_VELOCITY.md.
Reads files/mtimes and process lists only. Never opens any SQLite DB, never prints secrets.

Usage: progress_tracker.py [--no-heal] [--loop --interval 600]
"""
import argparse, datetime as dt, json, os, subprocess, sys, time
from pathlib import Path

REPO = Path("/workspace/master-betting")
OPS = REPO / "research" / "ops"
OUT_JSON = OPS / "PROGRESS_VELOCITY.json"
OUT_MD = OPS / "PROGRESS_VELOCITY.md"
ALERTS = OPS / "progress_alerts.jsonl"
DISP = OPS / "llm_routine_dispatcher"
PT = dt.timezone(dt.timedelta(hours=-8))
ZOMBIE_MIN = 90
SKIP_DIRS = {"__pycache__", "queue", "launched", "prompts", ".git"}
SKIP_SUFFIX = (".log", ".out", ".pid", ".lock", ".tmp", ".pyc", ".claim.json")
SKIP_NAMES = ("heartbeat", "status.json", "state.json", ".lock")


def now():
    return dt.datetime.now(PT)


def alive(pattern):
    if not pattern:
        return None
    try:
        return bool(subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True, timeout=10).stdout.strip())
    except Exception:
        return None


def is_artifact(p: Path):
    n = p.name
    if n.startswith(".") or n.endswith(SKIP_SUFFIX) or any(s in n for s in SKIP_NAMES):
        return False
    return p.suffix.lower() in (".md", ".json", ".csv", ".jsonl", ".parquet", ".txt")


def scan(roots, maxdepth=4, name_filter=None):
    """Return list of mtimes of artifact files under roots."""
    out = []
    for root in roots:
        root = Path(root)
        if not root.exists():
            continue
        base_depth = len(root.parts)
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in SKIP_DIRS]
            if len(Path(dp).parts) - base_depth >= maxdepth:
                dns[:] = []
            for fn in fns:
                p = Path(dp) / fn
                if not is_artifact(p):
                    continue
                if name_filter and not name_filter(p):
                    continue
                try:
                    out.append(p.stat().st_mtime)
                except OSError:
                    pass
    return out


def count_lines_today(path, ts_keys=("completed_pt", "at", "ts", "time")):
    return None


R = REPO / "research"
LANES = [
    dict(name="claude_architect", roots=[R / "claude_architect" / "reports"], maxdepth=1,
         filt=lambda p: p.suffix == ".md", proc="run_claude_parallel.py", kind="llm",
         queue=lambda: _claude_queued()),
    dict(name="freebuff_opencode", roots=[R / "freebuff_runs"], maxdepth=1,
         filt=lambda p: p.suffix in (".md", ".csv") and not p.name.startswith("MASTER_FINDINGS") or p.name.startswith("MASTER_FINDINGS"),
         proc="freebuff_runs/nonstop_daemon.py", kind="llm", queue=lambda: _fb_queued()),
    dict(name="llm_routine_dispatcher_reports", roots=[DISP / "reports"], maxdepth=1, proc=None, kind="output",
         queue=lambda: 0),
    dict(name="daex_cloud", roots=[R / "daex_cloud" / "outputs"], maxdepth=4, proc="daex_cloud/daex_247_daemon.py",
         kind="llm", queue=lambda: _count_files(R / "daex_cloud" / "queue", "*.md")),
    dict(name="agent37", roots=[R / "compute_lanes_gb175" / "agent37_outputs", R / "agent37_fleet" / "outputs",
                                R / "agent37_fleet" / "runs"], maxdepth=6,
         filt=lambda p: "/output/" in str(p) or p.name in ("done.json",) or p.suffix in (".md", ".csv"),
         proc="agent37", kind="compute", queue=lambda: _agent37_queue()),
    dict(name="ncaab_cbb", roots=[R / "ncaab"], maxdepth=4, proc="ncaab", kind="python",
         queue=lambda: 1),
    dict(name="alpha_scanner", roots=[R / "alpha_scanner"], maxdepth=2,
         proc="alpha_scanner", kind="python", queue=lambda: 1),
    dict(name="forward_tracker", roots=[R / "forward_tracker"], maxdepth=1, proc=None, kind="python",
         queue=lambda: 1),
]


def _count_files(d, pat):
    try:
        return len([p for p in Path(d).glob(pat) if p.is_file()])
    except Exception:
        return 0


def _claude_queued():
    try:
        q = json.loads((R / "claude_architect" / "queue.json").read_text())["items"]
        return sum(1 for x in q if x.get("status") in ("queued", "rate_limited", "in_progress", "running"))
    except Exception:
        return 0


def _fb_queued():
    d = R / "freebuff_runs" / "queue"
    try:
        return len([p for p in d.iterdir() if p.is_file() and p.suffix in (".md", ".txt", ".prompt")])
    except Exception:
        return 0


def _agent37_queue():
    n = 0
    for d in (R / "compute_lanes_gb175" / "manifests",):
        n += _count_files(d, "*.json")
    return n


def claude_completions(since_ts):
    """Completed Claude jobs from queue.json completed_pt (real completions, not file churn)."""
    try:
        q = json.loads((R / "claude_architect" / "queue.json").read_text())["items"]
    except Exception:
        return None
    n = 0
    for x in q:
        if x.get("status") == "completed" and x.get("completed_pt"):
            try:
                t = dt.datetime.fromisoformat(x["completed_pt"]).timestamp()
                if t >= since_ts:
                    n += 1
            except Exception:
                pass
    return n


def evaluate():
    t = now()
    ts = t.timestamp()
    midnight = dt.datetime.combine(t.date(), dt.time(0, 0), PT).timestamp()
    lanes = []
    for L in LANES:
        mt = scan(L["roots"], L.get("maxdepth", 4), L.get("filt"))
        last = max(mt) if mt else None
        rec = {
            "lane": L["name"], "kind": L["kind"],
            "artifacts_1h": sum(1 for m in mt if m >= ts - 3600),
            "artifacts_6h": sum(1 for m in mt if m >= ts - 6 * 3600),
            "artifacts_24h": sum(1 for m in mt if m >= ts - 24 * 3600),
            "artifacts_today": sum(1 for m in mt if m >= midnight),
            "last_artifact_pt": dt.datetime.fromtimestamp(last, PT).isoformat(timespec="minutes") if last else None,
            "minutes_since_last_artifact": round((ts - last) / 60, 1) if last else None,
            "process_alive": alive(L.get("proc")),
            "work_waiting": L["queue"](),
        }
        if L["name"] == "claude_architect":
            rec["completed_jobs_today"] = claude_completions(midnight)
            rec["completed_jobs_1h"] = claude_completions(ts - 3600)
        msl = rec["minutes_since_last_artifact"]
        zombie = (rec["process_alive"] is True and rec["work_waiting"] and (msl is None or msl > ZOMBIE_MIN)
                  and rec["artifacts_today"] >= 0)
        if L["kind"] == "output":
            zombie = False
        rec["status"] = ("ZOMBIE_ALIVE" if zombie else
                         "DEAD" if rec["process_alive"] is False else
                         "PRODUCING" if rec["artifacts_1h"] > 0 else
                         "SLOW" if msl is not None and msl <= ZOMBIE_MIN else "IDLE_NO_RECENT_OUTPUT")
        lanes.append(rec)
    return t, lanes


def heal(lanes):
    actions = []
    zombies = [l for l in lanes if l["status"] == "ZOMBIE_ALIVE"]
    for z in zombies:
        with open(ALERTS, "a") as f:
            f.write(json.dumps({"at": now().isoformat(timespec="seconds"), "lane": z["lane"],
                                "alert": "ZOMBIE_ALIVE", "minutes_since_last_artifact": z["minutes_since_last_artifact"],
                                "work_waiting": z["work_waiting"]}) + "\n")
    llm_bad = [z for z in zombies if z["lane"] in ("claude_architect", "freebuff_opencode", "daex_cloud")]
    sys.path.insert(0, str(DISP))
    try:
        import claude_failover
        s = claude_failover.run_failover(dry=False)
        actions += s.get("actions", [])
        if llm_bad and not s.get("actions"):
            actions.append("llm zombie flagged; failover found nothing reroutable")
    except Exception as e:
        actions.append(f"failover error {type(e).__name__}: {e}")
    return actions


def write(t, lanes, actions):
    data = {"generated_pt": t.isoformat(timespec="seconds"), "zombie_threshold_min": ZOMBIE_MIN,
            "lanes": lanes, "heal_actions": actions,
            "totals": {"artifacts_today": sum(l["artifacts_today"] for l in lanes),
                       "artifacts_1h": sum(l["artifacts_1h"] for l in lanes),
                       "zombies": [l["lane"] for l in lanes if l["status"] == "ZOMBIE_ALIVE"]}}
    tmp = OUT_JSON.with_suffix(".tmp"); tmp.write_text(json.dumps(data, indent=1)); os.replace(tmp, OUT_JSON)
    for l in lanes:
        if l["status"] in ("ZOMBIE_ALIVE", "DEAD"):
            with open(ALERTS, "a") as f:
                f.write(json.dumps({"at": t.isoformat(timespec="seconds"), "lane": l["lane"], "alert": l["status"],
                                    "minutes_since_last_artifact": l["minutes_since_last_artifact"],
                                    "work_waiting": l["work_waiting"],
                                    "action": ("failover reroutes stuck LLM briefs automatically; check harvest of remote outputs"
                                                if l["kind"] == "llm" else "check lane loop/supervisor")}) + "\n")
    lines = [f"# Progress velocity — real outputs per lane", "",
             f"Generated: {t:%Y-%m-%d %H:%M} PT. Counts are real artifacts (reports, results, ledgers, captures), "
             f"not heartbeats or logs. ZOMBIE_ALIVE = process running, work waiting, no real output for > {ZOMBIE_MIN} min.", "",
             "| Lane | Status | Last 1h | Last 6h | Last 24h | Today | Last output (PT) | Min since | Alive | Waiting |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for l in lanes:
        lines.append(f"| {l['lane']} | {l['status']} | {l['artifacts_1h']} | {l['artifacts_6h']} | {l['artifacts_24h']} | "
                     f"{l['artifacts_today']} | {(l['last_artifact_pt'] or '-')[5:16].replace('T', ' ')} | "
                     f"{l['minutes_since_last_artifact'] if l['minutes_since_last_artifact'] is not None else '-'} | "
                     f"{l['process_alive']} | {l['work_waiting']} |")
    cl = next((l for l in lanes if l["lane"] == "claude_architect"), {})
    if cl.get("completed_jobs_today") is not None:
        lines += ["", f"Claude completed jobs (queue.json): today {cl['completed_jobs_today']}, last 1h {cl['completed_jobs_1h']}."]
    try:
        fs = json.loads((DISP / "failover_status.json").read_text())
        h = fs["health"]
        lines += ["", "## Failover chain health",
                  f"- Claude: {'available' if h['claude']['available'] else 'UNAVAILABLE ' + ', '.join(h['claude']['reasons'])} "
                  f"(completions last 30m: {h['claude']['completions_30m']})",
                  f"- Freebuff/OpenCode: {'available' if h['freebuff']['available'] else 'UNAVAILABLE ' + ', '.join(h['freebuff']['reasons'])}",
                  f"- DAEX: {'available' if h['daex']['available'] else 'UNAVAILABLE ' + ', '.join(h['daex']['reasons'])}",
                  f"- DeepSeek API fallback: {'ready' if h['deepseek']['available'] else 'not ready'}",
                  f"- Last failover pass: {fs['at']}; actions: {fs['actions'] or 'none'}"]
    except Exception:
        pass
    lines += ["", f"Totals: {data['totals']['artifacts_today']} artifacts today, {data['totals']['artifacts_1h']} in the last hour. "
              f"Zombie lanes: {', '.join(data['totals']['zombies']) or 'none'}.",
              f"Heal actions this pass: {actions or 'none'}", ""]
    tmp = OUT_MD.with_suffix(".tmp"); tmp.write_text("\n".join(lines)); os.replace(tmp, OUT_MD)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-heal", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=600)
    a = ap.parse_args()
    while True:
        t, lanes = evaluate()
        actions = [] if a.no_heal else heal(lanes)
        d = write(t, lanes, actions)
        print(json.dumps({"generated_pt": d["generated_pt"], "totals": d["totals"],
                          "lanes": {l["lane"]: l["status"] for l in lanes}, "heal": actions}))
        if not a.loop:
            break
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
