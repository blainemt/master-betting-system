#!/usr/bin/env python3
"""GB-177 isolated failover test. Uses temp directories only; live queues are never touched.
Exercises: Claude healthy (no spill), Claude down -> Tier 1 Freebuff/OpenCode, Tier 1 down -> Tier 2 DAEX,
Tiers 1+2 down -> Tier 3 DeepSeek staging, new-routine routing while Claude is down, and filename
conventions for the Freebuff/OpenCode claim rules."""
import datetime as dt, json, os, re, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import claude_failover as cf
import llm_routine_dispatcher as d

PT = cf.PT
results = {}


def setup(td, claude_down):
    td = Path(td)
    cf.BASE = td / "base"; cf.BASE.mkdir(parents=True, exist_ok=True); cf.REPORTS = cf.BASE / "reports"
    cf.LEDGER = cf.BASE / "failover_ledger.jsonl"; cf.STATUS = cf.BASE / "failover_status.json"
    cf.DS_PENDING = cf.BASE / "deepseek_pending"
    cf.CLA_DIR = td / "cla"; (cf.CLA_DIR / "reports").mkdir(parents=True)
    cf.CLA_QUEUE = cf.CLA_DIR / "queue.json"; cf.CLA_STATE = cf.CLA_DIR / "state.json"
    cf.CLA_LOCK = td / "cla.lock"; cf.FABLE_MARK = cf.CLA_DIR / "fable_reset_state.json"
    cf.FB_DIR = td / "fb"; cf.FB_QUEUE = cf.FB_DIR / "queue"; cf.FB_LAUNCHED = cf.FB_QUEUE / "launched"
    cf.FB_LOGS = cf.FB_DIR / "logs"; cf.FB_LAUNCHED.mkdir(parents=True); cf.FB_LOGS.mkdir()
    cf.DAEX_DIR = td / "daex"; cf.DAEX_QUEUE = cf.DAEX_DIR / "queue"; cf.DAEX_DISPATCHED = cf.DAEX_DIR / "dispatched"
    cf.DAEX_QUEUE.mkdir(parents=True); cf.DAEX_DISPATCHED.mkdir(); cf.DAEX_LOG = cf.DAEX_DIR / "daex.log"
    cf.DAEX_LOG.write_text("ok\n")
    cf.DS_RUNNER = td / "runner.py"; cf.DS_RUNNER.write_text("# stub\n")
    old = (dt.datetime.now(PT) - dt.timedelta(minutes=40)).isoformat(timespec="seconds")
    cf.CLA_QUEUE.write_text(json.dumps({"items": [
        {"id": "LLMR-top_bets_prep-20261228-0900", "status": "queued", "priority": 1, "kind": "routine",
         "title": "Top bets prep", "brief": "prep", "inputs": ["research/forward_tracker"], "added_pt": old},
        {"id": "CLA-900", "status": "queued", "priority": 2, "kind": "research", "title": "spec", "brief": "x",
         "added_pt": old},
        {"id": "CLA-901", "status": "in_progress", "priority": 2, "title": "running", "added_pt": old},
    ]}))
    cf.CLA_STATE.write_text(json.dumps({"consecutive_rate_limits": 3 if claude_down else 0,
                                        "backoff_until_epoch": time.time() + 600 if claude_down else 0}))
    lines = []
    for i in range(3):
        ts = (dt.datetime.now(PT) - dt.timedelta(minutes=5 + i)).isoformat(timespec="seconds")
        if claude_down:
            lines.append(f"[{ts}] w2 RATE_LIMIT CLA-90{i} (8s) — shared 5m cooldown set")
        else:
            lines.append(f"[{ts}] w2 DONE CLA-90{i} (600s, 30000B)")
    (cf.CLA_DIR / "worker2.log").write_text("\n".join(lines) + "\n")
    return td


def fake_procs(alive_map):
    cf._proc_alive = lambda pat: alive_map.get(pat, True)


ALL_UP = {}
T1_DOWN = {"freebuff_runs/nonstop_daemon.py": False, "freebuff_runs/opencode_daemon.py": False}
T12_DOWN = dict(T1_DOWN, **{"daex_cloud/daex_247_daemon.py": False})

with tempfile.TemporaryDirectory() as td:
    setup(td, claude_down=False); fake_procs(ALL_UP)
    s = cf.run_failover(dry=False)
    q = json.loads(cf.CLA_QUEUE.read_text())["items"]
    results["claude_healthy_no_spill"] = (s["health"]["claude"]["available"] and not s["actions"]
                                          and all(x["status"] != "rerouted_failover" for x in q))

with tempfile.TemporaryDirectory() as td:
    setup(td, claude_down=True); fake_procs(ALL_UP)
    dry = cf.run_failover(dry=True, force_claude_down=False)
    s = cf.run_failover(dry=False)
    files = sorted(p.name for p in cf.FB_QUEUE.glob("*LLMR-*"))
    q = {x["id"]: x["status"] for x in json.loads(cf.CLA_QUEUE.read_text())["items"]}
    oc_claimable = all(f.endswith(".txt") and re.sub(r"^\d+_", "", f).upper().startswith(
        ("FBQ-", "SLQ-", "DISC-", "GH-", "XRES-", "EXT-", "NFL-")) for f in files)
    results["tier1_freebuff_opencode"] = {
        "ok": (not s["health"]["claude"]["available"] and len(files) == 2 and oc_claimable
               and q["LLMR-top_bets_prep-20261228-0900"] == "rerouted_failover" and q["CLA-901"] == "in_progress"
               and not list(cf.DAEX_QUEUE.glob("*LLMR*"))),
        "claude_reasons": s["health"]["claude"]["reasons"], "files": files, "opencode_claimable": oc_claimable,
        "dry_actions": dry["actions"], "actions": s["actions"], "claude_status": q}

with tempfile.TemporaryDirectory() as td:
    setup(td, claude_down=True); fake_procs(T1_DOWN)
    s = cf.run_failover(dry=False)
    files = sorted(p.name for p in cf.DAEX_QUEUE.glob("*LLMR*"))
    results["tier2_daex"] = {"ok": len(files) == 2 and files[0].startswith("00_LLMR-") and files[0] < "auto-000001"
                             and not list(cf.FB_QUEUE.glob("*LLMR*")),
                             "freebuff_reasons": s["health"]["freebuff"]["reasons"], "files": files,
                             "actions": s["actions"]}

with tempfile.TemporaryDirectory() as td:
    setup(td, claude_down=True); fake_procs(T12_DOWN)
    s = cf.run_failover(dry=False)
    staged = sorted(p.name for p in cf.DS_PENDING.glob("*.md")) if cf.DS_PENDING.exists() else []
    results["tier3_deepseek_staged"] = {"ok": len(staged) == 2 and not list(cf.DAEX_QUEUE.glob("*LLMR*")),
                                        "staged": staged, "actions": s["actions"]}
    # Tier-3 runner on the staged brief with a mocked API (no network)
    sys.path.insert(0, str(HERE.parent))
    import deepseek_fallback_runner as ds
    ds.PENDING = cf.DS_PENDING; ds.REPORTS = cf.REPORTS; ds.DONE = cf.BASE / "deepseek_done"; ds.USAGE = cf.BASE / "u.json"
    r = ds.run(max_n=1, api=lambda p, timeout=0: ("## Summary\nmock", {"total_tokens": 5}))
    results["tier3_deepseek_runner_mock"] = {"ok": bool(r) and r[0]["result"] == "report_written", "run": r}

with tempfile.TemporaryDirectory() as td:
    setup(td, claude_down=True); fake_procs(ALL_UP)
    d.BASE = cf.BASE; d.LOG = cf.BASE / "dispatcher.log"
    routine = next(r for r in d.ROUTINES if r["lane"] == "claude")
    fname, res, lane = d.route_claude_routine_failover(routine, "0900", "2026-12-28", False)
    results["new_routine_routed_when_claude_down"] = {"ok": lane == "failover_freebuff" and res == "queued",
                                                      "lane": lane, "file": fname, "result": res}

with tempfile.TemporaryDirectory() as td:
    # stuck Tier-1 brief escalates to DAEX
    setup(td, claude_down=False); fake_procs(ALL_UP)
    p = cf.FB_QUEUE / "00_FBQ-LLMR-LLMR-stuck-test.txt"; p.write_text("# stuck brief\n")
    old = time.time() - 30 * 60; os.utime(p, (old, old))
    s = cf.run_failover(dry=False)
    results["stuck_tier1_escalates"] = {"ok": bool(list(cf.DAEX_QUEUE.glob("*stuck-test*"))) and not p.exists(),
                                        "actions": s["actions"]}

ok = all(v if isinstance(v, bool) else v["ok"] for v in results.values())
print(json.dumps({"all_ok": ok, **results}, indent=1, default=str))
