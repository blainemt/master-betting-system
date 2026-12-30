#!/usr/bin/env python3
"""Free 24/7 Automated Incremental Lakehouse Refresh Loop (Zero Grok Tokens)."""
import argparse, datetime as dt, json, os, subprocess, sys, time

ROOT = "/workspace/master-betting"
ALERT_DIR = f"{ROOT}/research/data_arch/alerts"
os.makedirs(ALERT_DIR, exist_ok=True)
HEARTBEAT = f"{ALERT_DIR}/refresh_heartbeat.json"

STEPS = [
    ("ingest_multiseason",  ["python3", "research/data_arch/ingest_multiseason.py"]),
    ("lakehouse_v2",        ["python3", "research/data_arch/lakehouse_v2.py"]),
    ("dq_and_freshness",    ["python3", "research/data_arch/dq_and_freshness.py"]),
    ("shot_science_report", ["python3", "research/data_arch/prop_trends_and_shot_science.py"]),
    ("x_account_monitor",   ["python3", "research/data_arch/x_account_monitor.py"]),
]

def run_cycle():
    t0 = time.time()
    step_results = []
    for name, cmd in STEPS:
        st = time.time()
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        step_results.append({"step": name, "exit_code": p.returncode, "sec": round(time.time() - st, 2), "tail": (p.stdout or p.stderr)[-250:]})
        print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {name}: rc={p.returncode} ({round(time.time()-st,1)}s)", flush=True)
    hb = {"last_run_pt": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S PT"), "total_sec": round(time.time() - t0, 2), "all_ok": all(s["exit_code"] == 0 for s in step_results), "steps": step_results}
    with open(HEARTBEAT, "w") as f: json.dump(hb, f, indent=2)
    return hb["all_ok"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval-hours", type=float, default=6.0)
    args = ap.parse_args()
    if args.once: sys.exit(0 if run_cycle() else 1)
    while True:
        try: run_cycle()
        except Exception as e: print(f"[ERR] {e}", flush=True)
        time.sleep(max(300, int(args.interval_hours * 3600)))

if __name__ == "__main__":
    main()