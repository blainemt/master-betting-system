#!/usr/bin/env python3
"""Unified throughput heartbeat (GB-153).

Checks real throughput and freshness (not just PID liveness) across:
  a) Claude 8-worker queue: research/claude_architect/queue.json (claimable count,
     in-progress count, completions in the last hour), recent report mtimes, and
     zero_idle_watchdog.log recency;
  b) Freebuff: nonstop_daemon.py process, logs/nonstop_daemon.log heartbeat recency,
     running status files, and recent report/script writes;
  c) Odds API / paid feeds: newest file under data/_guardian_paid_feeds/ per source,
     Odds API historical manifest, prewarm odds cache;
  d) Pre-warmed pool: data/prewarm_pool/latest_pool.json age and leg counts.

Writes research/ops/heartbeat_latest.json. Safe auto-healing (only with --heal):
  * runs research/claude_architect/auto_replenish.py when claimable Claude briefs < 16
    (that script takes the shared claim lock and is idempotent);
  * rebuilds the pre-warmed pool (GET-only) when latest_pool.json is older than 20 min.
Never places bets, never restarts other daemons, never opens master.db/pm.db/snapshots.db.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
PT = ZoneInfo("America/Los_Angeles")
CLAUDE = REPO / "research" / "claude_architect"
FREEBUFF = REPO / "research" / "freebuff_runs"
PAID = REPO / "data" / "_guardian_paid_feeds"
PREWARM = REPO / "data" / "prewarm_pool" / "latest_pool.json"
OUT = REPO / "research" / "ops" / "heartbeat_latest.json"
MIN_CLAUDE_QUEUED = 16


def now() -> float:
    return time.time()


def age_min(path: Path) -> Optional[float]:
    try:
        return round((now() - path.stat().st_mtime) / 60.0, 1)
    except OSError:
        return None


def newest(paths) -> Optional[Path]:
    best, bt = None, -1.0
    for p in paths:
        try:
            t = p.stat().st_mtime
        except OSError:
            continue
        if t > bt:
            best, bt = p, t
    return best


def pgrep(pattern: str) -> list:
    try:
        r = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True, timeout=20)
        return [int(x) for x in r.stdout.split() if x.strip().isdigit()]
    except Exception:
        return []


def tail_lines(path: Path, n: int = 40) -> list:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 20000))
            return f.read().decode(errors="replace").splitlines()[-n:]
    except OSError:
        return []


def status_from(checks: dict) -> str:
    vals = list(checks.values())
    if any(v == "down" for v in vals):
        return "down"
    if any(v == "stale" for v in vals):
        return "stale"
    if any(v == "warn" for v in vals):
        return "warn"
    return "ok"


def parse_pt(s) -> Optional[datetime]:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=PT)
    except Exception:
        return None


def check_claude() -> dict:
    res: dict = {"checks": {}}
    qpath = CLAUDE / "queue.json"
    try:
        q = json.loads(qpath.read_text())
        items = q.get("items", [])
    except Exception as exc:
        return {"status": "down", "error": "queue read failed: %s" % exc, "checks": {"queue": "down"}}
    counts: dict = {}
    for it in items:
        counts[str(it.get("status"))] = counts.get(str(it.get("status")), 0) + 1
    claimable = counts.get("queued", 0) + counts.get("rate_limited", 0)
    in_prog = counts.get("in_progress", 0) + counts.get("running", 0)
    nowdt = datetime.now(PT)
    completed_60 = 0
    completed_180 = 0
    for it in items:
        if it.get("status") != "completed":
            continue
        t = None
        for k in ("completed_pt", "finished_pt", "done_pt", "updated_pt", "ended_pt"):
            t = parse_pt(it.get(k))
            if t:
                break
        if t is None and it.get("report"):
            rp = REPO / it["report"]
            if rp.exists():
                t = datetime.fromtimestamp(rp.stat().st_mtime, PT)
        if t:
            mins = (nowdt - t).total_seconds() / 60
            completed_60 += mins <= 60
            completed_180 += mins <= 180
    reports = [p for p in (CLAUDE / "reports").glob("*.md")] if (CLAUDE / "reports").exists() else []
    newest_report = newest(reports)
    reports_60 = sum(1 for p in reports if (age_min(p) if age_min(p) is not None else 1e9) <= 60)
    reports_180 = sum(1 for p in reports if (age_min(p) if age_min(p) is not None else 1e9) <= 180)
    workers = sorted(w for w in range(2, 9) if pgrep(r"run_claude_parallel\.py --worker-id %d( |$)" % w))
    wd_log = CLAUDE / "zero_idle_watchdog.log"
    wd_age = age_min(wd_log)
    wd_tail = tail_lines(wd_log, 3)
    ar_age = age_min(CLAUDE / "auto_replenish.log")
    res.update(queue_counts=counts, claimable=claimable, in_progress=in_prog, queue_updated_pt=q.get("updated_pt"),
               completed_last_60m=completed_60, completed_last_180m=completed_180,
               newest_report=str(newest_report.relative_to(REPO)) if newest_report else None,
               newest_report_age_min=age_min(newest_report) if newest_report else None,
               reports_written_last_60m=reports_60, reports_written_last_180m=reports_180,
               parallel_workers_running=workers, watchdog_log_age_min=wd_age,
               watchdog_running=bool(pgrep("zero_idle_watchdog.py")), watchdog_tail=wd_tail,
               auto_replenish_log_age_min=ar_age)
    c = res["checks"]
    c["queue_depth"] = "ok" if claimable >= MIN_CLAUDE_QUEUED else "warn"
    nr = res["newest_report_age_min"]
    if in_prog > 0 and (reports_60 > 0 or completed_60 > 0):
        c["throughput"] = "ok"
    elif reports_180 > 0 or completed_180 > 0:
        c["throughput"] = "warn"
    else:
        c["throughput"] = "stale"
    c["watchdog"] = "ok" if wd_age is not None and wd_age <= 5 else ("warn" if wd_age is not None and wd_age <= 15 else "down")
    c["workers"] = "ok" if len(workers) >= 4 else ("warn" if workers else "down")
    res["status"] = status_from(c)
    return res


def check_freebuff() -> dict:
    res: dict = {"checks": {}}
    procs = pgrep("freebuff")
    daemon = pgrep("nonstop_daemon.py")
    log = FREEBUFF / "logs" / "nonstop_daemon.log"
    log_age = age_min(log)
    tail = tail_lines(log, 30)
    hb = [ln for ln in tail if "heartbeat:" in ln]
    active = None
    if hb:
        m = re.search(r"active=(\d+)/(\d+)", hb[-1])
        if m:
            active = {"active": int(m.group(1)), "cap": int(m.group(2))}
    statuses = list((FREEBUFF / "logs").glob("*.status.json"))
    running = 0
    fresh_status = 0
    for p in statuses:
        a = age_min(p)
        if a is not None and a <= 10:
            fresh_status += 1
            try:
                if json.loads(p.read_text()).get("state") == "running":
                    running += 1
            except Exception:
                pass
    outs = [p for p in FREEBUFF.iterdir() if p.is_file() and p.suffix in (".md", ".py", ".json")]
    out_60 = sum(1 for p in outs if (age_min(p) if age_min(p) is not None else 1e9) <= 60)
    out_180 = sum(1 for p in outs if (age_min(p) if age_min(p) is not None else 1e9) <= 180)
    newest_out = newest(outs)
    pending = len([p for p in (FREEBUFF / "queue").glob("*.txt")]) if (FREEBUFF / "queue").exists() else None
    res.update(freebuff_processes=len(procs), daemon_running=bool(daemon), daemon_log_age_min=log_age,
               last_daemon_heartbeat=hb[-1][:200] if hb else None, daemon_active=active,
               status_files_fresh_10m=fresh_status, sessions_running=running,
               outputs_written_last_60m=out_60, outputs_written_last_180m=out_180,
               newest_output=newest_out.name if newest_out else None,
               newest_output_age_min=age_min(newest_out) if newest_out else None,
               pending_queue_files=pending)
    c = res["checks"]
    c["daemon"] = "ok" if daemon and log_age is not None and log_age <= 15 else ("warn" if daemon else "down")
    if out_60 > 0 or running > 0:
        c["throughput"] = "ok"
    elif out_180 > 0:
        c["throughput"] = "warn"
    else:
        c["throughput"] = "stale"
    res["status"] = status_from(c)
    return res


def _newest_under(d: Path) -> Optional[Path]:
    best, bt = None, -1.0
    for root, _dirs, files in os.walk(d):
        for f in files:
            p = Path(root) / f
            try:
                t = p.stat().st_mtime
            except OSError:
                continue
            if t > bt:
                best, bt = p, t
    return best


def check_feeds(paid_stale_hours=36.0) -> dict:
    res: dict = {"checks": {}, "paid_feeds": {}}
    if PAID.exists():
        for src in sorted(p for p in PAID.iterdir() if p.is_dir()):
            n = _newest_under(src)
            a = age_min(n) if n else None
            res["paid_feeds"][src.name] = {"newest": str(n.relative_to(REPO)) if n else None, "age_min": a,
                                          "fresh": a is not None and a <= paid_stale_hours * 60}
        mans = sorted(PAID.glob("manifest_*.json"))
        if mans:
            res["paid_manifest"] = {"file": mans[-1].name, "age_min": age_min(mans[-1])}
    fresh = [k for k, v in res["paid_feeds"].items() if v["fresh"]]
    res["paid_feeds_fresh"] = "%d/%d" % (len(fresh), len(res["paid_feeds"]))
    res["checks"]["paid_feeds"] = "ok" if res["paid_feeds"] and len(fresh) == len(res["paid_feeds"]) else (
        "warn" if fresh else "stale")
    om = REPO / "data" / "odds_api_historical" / "manifest.json"
    if om.exists():
        try:
            m = json.loads(om.read_text())
            res["odds_api_historical"] = {"status": m.get("status"), "age_min": age_min(om)}
        except Exception:
            res["odds_api_historical"] = {"status": "unreadable", "age_min": age_min(om)}
    cache = REPO / "data" / "prewarm_pool" / "odds_cache"
    games = sorted(cache.glob("game_*.json")) if cache.exists() else []
    res["odds_api_live_cache"] = {p.name: age_min(p) for p in games}
    if games:
        mx = max(age_min(p) or 0 for p in games)
        res["checks"]["odds_api_live"] = "ok" if mx <= 30 else ("warn" if mx <= 180 else "stale")
    else:
        res["checks"]["odds_api_live"] = "warn"
    harv = pgrep("harvest_historical_odds.py")
    res["odds_api_backfill_running"] = bool(harv)
    res["status"] = status_from(res["checks"])
    return res


def check_prewarm(stale_min=20.0) -> dict:
    res: dict = {"checks": {}}
    if not PREWARM.exists():
        return {"status": "down", "checks": {"pool": "down"}, "error": "latest_pool.json missing"}
    a = age_min(PREWARM)
    try:
        d = json.loads(PREWARM.read_text())
    except Exception as exc:
        return {"status": "down", "checks": {"pool": "down"}, "error": str(exc)}
    rungs = {r: (PREWARM.parent / ("rung_%dX.json" % r)).exists() for r in (100, 250, 500, 1000)}
    res.update(age_min=a, generated_pt=d.get("generated_pt"), pool_legs=d.get("pool_legs"),
               structured_prob_legs=d.get("structured_prob_legs"), no_model_p_legs=d.get("no_model_p_legs"),
               pool_by_phase=d.get("pool_by_phase"), pool_by_sport=d.get("pool_by_sport"),
               rung_files_present=rungs, kalshi_non_get_calls=d.get("kalshi_non_get_calls"))
    res["checks"]["freshness"] = "ok" if a is not None and a <= stale_min else (
        "warn" if a is not None and a <= 2 * stale_min else "stale")
    res["checks"]["rungs"] = "ok" if all(rungs.values()) else "warn"
    legs = d.get("pool_legs") or 0
    structured = d.get("structured_prob_legs") or 0
    res["checks"]["coverage"] = "ok" if legs and structured / legs >= 0.8 else "warn"
    res["status"] = status_from(res["checks"])
    return res


def heal(report: dict, *, allow_prewarm=True) -> list:
    actions = []
    cl = report["claude"]
    if isinstance(cl.get("claimable"), int) and cl["claimable"] < MIN_CLAUDE_QUEUED:
        try:
            r = subprocess.run([sys.executable, str(CLAUDE / "auto_replenish.py")], capture_output=True,
                               text=True, timeout=180, cwd=str(REPO))
            out = (r.stdout or "").strip().splitlines()
            actions.append({"action": "auto_replenish", "rc": r.returncode, "tail": out[-1][:300] if out else "",
                            "claimable_before": cl["claimable"]})
        except Exception as exc:
            actions.append({"action": "auto_replenish", "error": str(exc)})
    pw = report["prewarm_pool"]
    if allow_prewarm and pw.get("status") in ("down", "stale") or (
            allow_prewarm and (pw.get("age_min") or 0) > 20):
        try:
            r = subprocess.run([sys.executable, str(REPO / "research" / "live_snipe" / "prewarm_pool.py"),
                                "--include-next-day"], capture_output=True, text=True, timeout=600, cwd=str(REPO))
            actions.append({"action": "rebuild_prewarm_pool", "rc": r.returncode,
                            "tail": (r.stdout or r.stderr).strip().splitlines()[-1][:300] if (r.stdout or r.stderr) else ""})
        except Exception as exc:
            actions.append({"action": "rebuild_prewarm_pool", "error": str(exc)})
    return actions


def mem_available_mib() -> float:
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                return round(int(line.split()[1]) / 1024.0)
    except Exception:
        pass
    return 0.0


def run(args) -> dict:
    report = {
        "generated_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "claude": check_claude(),
        "freebuff": check_freebuff(),
        "feeds": check_feeds(),
        "prewarm_pool": check_prewarm(),
        "box": {"load_avg": [round(x, 1) for x in os.getloadavg()], "mem_available_mib": mem_available_mib()},
    }
    actions = heal(report, allow_prewarm=not args.no_prewarm_heal) if args.heal else []
    if actions:
        # re-check healed components
        if any(a["action"] == "auto_replenish" for a in actions):
            report["claude_after_heal"] = check_claude()
        if any(a["action"] == "rebuild_prewarm_pool" for a in actions):
            report["prewarm_pool_after_heal"] = check_prewarm()
    report["heal_enabled"] = bool(args.heal)
    report["heal_actions"] = actions
    sts = [report[k]["status"] for k in ("claude", "freebuff", "feeds", "prewarm_pool")]
    report["overall"] = "down" if "down" in sts else "stale" if "stale" in sts else "warn" if "warn" in sts else "ok"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=1, default=str))
    os.replace(tmp, out)
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--heal", action="store_true", help="run safe auto-healing")
    ap.add_argument("--no-prewarm-heal", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval-min", type=float, default=5.0)
    a = ap.parse_args(argv)
    while True:
        rep = run(a)
        print(json.dumps({"generated_pt": rep["generated_pt"], "overall": rep["overall"],
                          "claude": {k: rep["claude"].get(k) for k in ("status", "claimable", "in_progress", "reports_written_last_60m", "parallel_workers_running")},
                          "freebuff": {k: rep["freebuff"].get(k) for k in ("status", "sessions_running", "outputs_written_last_60m", "daemon_log_age_min")},
                          "feeds": {k: rep["feeds"].get(k) for k in ("status", "paid_feeds_fresh")},
                          "prewarm_pool": {k: rep["prewarm_pool"].get(k) for k in ("status", "age_min", "pool_legs", "structured_prob_legs")},
                          "heal_actions": rep["heal_actions"]}))
        if not a.loop:
            return 0
        time.sleep(max(60.0, a.interval_min * 60))


if __name__ == "__main__":
    sys.exit(main())
