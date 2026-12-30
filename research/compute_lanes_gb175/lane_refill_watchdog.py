#!/usr/bin/env python3
"""GB-175 paid-lane refill watchdog (stdlib only, lightweight, research only).

Every cycle (default 180 s):
  Agent37: if the agent37_247_daemon queue and its running/ dir are both empty and no batch is
           running, enqueue the next inverse-line / near-miss wave (new wave number = shifted
           price-band grid = new tested versions). Stops enqueueing when the daemon reports
           budget_guard, estimated spend is within $0.50 of the $75 hard cap, or balance <= $1.
  Runpod:  SSH to the registered pod. Collects finished sport outputs. If no sweep is running:
             - suite finished (exit_code 0): launch the next suite (3 new waves),
             - suite died unfinished: relaunch the unfinished waves (max 3 tries each).
           If unreachable, record pod_unreachable: a stopped pod can only be restarted through the
           Runpod connector, which this script cannot call.
  Ledger:  every collected summary's variants_tested is appended once to
           multiple_testing_ledger_gb175.jsonl.

Never touches DBs, live models, bets, port 8787, or other lanes' queues beyond appending gb175 specs
to the Agent37 queue.
"""
import fcntl, json, os, shlex, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/workspace/master-betting")
W = ROOT / "research/compute_lanes_gb175"
A37_WORK = ROOT / "research/freebuff_runs/fbq_agent37_247_work"
QUEUE = A37_WORK / "queue"
RUNNING = A37_WORK / "daemon_state/running"
DAEMON_STATE = A37_WORK / "daemon_state/daemon_state.json"
STATE = W / "watchdog_state.json"
LOG = W / "watchdog.log"
LEDGER = W / "multiple_testing_ledger_gb175.jsonl"
KEY = "/workspace/runpod_gpu_keys/id_ed25519_runpod"
SCRIPT = W / "jobs/inverse_nearmiss_sweep.py"
SPORTS = ["NBA", "NFL", "NHL", "NCAAB", "ALL"]
INTERVAL = int(os.environ.get("GB175_INTERVAL", "180"))
SSH_OPTS = ["-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR"]


# CoS-111: Runpod first; Agent37 only after Runpod is exhausted or unavailable.
def compute_budget():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "cos111_runpod_budget", ROOT / "research/runpod_gpu/runpod_budget.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compute_provider():
    try:
        return compute_budget().select_provider()
    except Exception:
        return "agent37"


def compute_error(detail):
    try:
        return compute_budget().report_error(detail)
    except Exception:
        return False


_SOURCE = Path(__file__).resolve()
_SOURCE_MTIME = _SOURCE.stat().st_mtime_ns


def reload_if_changed(lock):
    """Between cycles, load updated routing code without a supervisor restart."""
    try:
        changed = _SOURCE.stat().st_mtime_ns != _SOURCE_MTIME
    except OSError:
        return
    if changed:
        import py_compile
        try:
            py_compile.compile(str(_SOURCE), doraise=True)
        except Exception as e:
            log(f"reload skipped: {e}")
            return
        lock.close()
        os.execv(sys.executable, [sys.executable] + (
            ["-S"] if sys.flags.no_site else []) + ["-u", str(_SOURCE)] + sys.argv[1:])


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    with open(LOG, "a") as f:
        f.write(f"[{now()}] {msg}\n")


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"next_agent37_wave": 9, "next_runpod_wave": 9,
                "runpod": {"pod_id": "tnxn88y9pb1y45", "host": "194.68.245.204", "port": 22134},
                "collected": [], "relaunches": {}}


def save_state(s):
    s["updated_at"] = now()
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2))
    os.replace(tmp, STATE)


def jload(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return default


def ledger_add(state, key, summary, lane):
    if key in state["collected"]:
        return
    state["collected"].append(key)
    row = {"recorded_at": now(), "lane": lane, "key": key, "study": summary.get("study"),
           "wave": summary.get("wave"), "sport": summary.get("sport"),
           "variants_tested": summary.get("variants_tested"), "variants_scored": summary.get("variants_scored"),
           "candidates": summary.get("candidates_passing_bootstrap_and_bonferroni"),
           "skipped": summary.get("skipped"), "research_only": True, "promoted": False}
    with open(LEDGER, "a") as f:
        f.write(json.dumps(row) + "\n")


# ------------------------------------------------------------------ Agent37
def write_agent37_manifest(wave):
    jobs = []
    for s in SPORTS:
        jobs.append({"name": f"inverse_nearmiss_{s}_w{wave}", "script": "../jobs/inverse_nearmiss_sweep.py",
                     "args": ["--sport", s, "--wave", str(wave), "--input-file", "fs_parlay_legs.parquet",
                              "--boot", "20000", "--perm", "5000"],
                     "inputs": ["../inputs/fs_parlay_legs.parquet"]})
    p = W / f"manifests/agent37_inverse_nearmiss_wave{wave}.json"
    p.write_text(json.dumps({"jobs": jobs}, indent=2))
    return p


def agent37_cycle(state):
    ds = jload(DAEMON_STATE, {}) or {}
    q = list(QUEUE.glob("*.json"))
    r = list(RUNNING.glob("*.json"))
    status = ds.get("status")
    spent = float(ds.get("cycle_estimated_spend_usd") or 0.0)
    bal = ds.get("last_balance_usd")
    info = {"queue": len(q), "running": len(r), "daemon_status": status, "spent": spent, "balance": bal,
            "active_batch": (ds.get("active_batch") or {}).get("batch_id")}
    for od in sorted((W / "agent37_outputs").glob("inverse_nearmiss_wave*")):
        for sj in od.glob("*/output/summary_*.json"):
            s = jload(sj)
            if s:
                ledger_add(state, f"agent37:{sj.relative_to(W)}", s, "agent37")
    rp_status = (state.get("runpod_status") or {}).get("status")
    if compute_provider() == "runpod" and rp_status != "pod_unreachable":
        info["action"] = "standby_runpod_first"
        return info
    if q or r or status == "running":
        info["action"] = "busy_or_queued"
        return info
    if status == "budget_guard" or spent >= 74.5 or (bal is not None and float(bal) <= 1.0):
        info["action"] = "budget_stop"
        return info
    wave = int(state.get("next_agent37_wave", 9))
    manifest = write_agent37_manifest(wave)
    spec = {"batch_id": f"gb175_inverse_nearmiss_wave{wave}", "manifest": str(manifest),
            "output_dir": str(W / f"agent37_outputs/inverse_nearmiss_wave{wave}"), "parallel": 5, "memory": 16,
            "type": "performance", "timeout": 14400, "total_budget": 75, "pip": ["numpy", "pandas", "pyarrow"]}
    tmp = QUEUE / f".gb175_w{wave}.tmp"
    tmp.write_text(json.dumps(spec))
    os.replace(tmp, QUEUE / f"gb175_w{wave:03d}_inverse_nearmiss_wave{wave}.json")
    state["next_agent37_wave"] = wave + 1
    info["action"] = f"enqueued_wave{wave}"
    log(f"agent37 enqueued wave {wave}")
    return info


# ------------------------------------------------------------------ Runpod
def ssh(rp, remote, timeout=60):
    cmd = ["ssh", "-n", "-i", KEY, "-p", str(rp["port"])] + SSH_OPTS + ["-o", "ConnectTimeout=20",
           f"root@{rp['host']}", remote]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as e:
        return 255, "", str(e)


def download_dir(rp, remote, local):
    local.mkdir(parents=True, exist_ok=True)
    p1 = subprocess.Popen(["ssh", "-n", "-i", KEY, "-p", str(rp["port"])] + SSH_OPTS + [f"root@{rp['host']}",
                           f"tar -C {shlex.quote(remote)} -cf - ."], stdout=subprocess.PIPE)
    p2 = subprocess.Popen(["tar", "-C", str(local), "-xf", "-"], stdin=p1.stdout)
    p1.stdout.close(); p2.communicate(); p1.wait()
    return p1.returncode == 0 and p2.returncode == 0


def suite_script(waves):
    lines = ["#!/bin/bash", "# GB-175 Runpod inverse-line / near-miss suite (research only), auto-generated.",
             "cd /root/batch21", "PY=/root/batch21/venv/bin/python", "rm -f /root/batch21/exit_code"]
    for w in waves:
        lines += [f"mkdir -p artifacts/wave{w}", f'echo "WAVE {w} START $(date -u +%FT%TZ)"', "pids=()",
                  "for s in NBA NFL NHL NCAAB ALL; do", f"  mkdir -p artifacts/wave{w}/$s",
                  f"  ( cd artifacts/wave{w}/$s && $PY -u /root/batch21/inverse_nearmiss_sweep.py --sport $s --wave {w} \\",
                  "      --input-file /root/batch21/fs_parlay_legs.parquet --out-dir . --boot 40000 --perm 10000 > run.log 2>&1; echo $? > exit_code ) &",
                  "  pids+=($!)", "done", 'for p in "${pids[@]}"; do wait $p; done',
                  f'echo "WAVE {w} END $(date -u +%FT%TZ)"']
    lines += ["echo 0 > /root/batch21/exit_code", "echo DONE"]
    return "\n".join(lines) + "\n"


def launch_suite(rp, waves, tag):
    if compute_provider() != "runpod":
        return False, "Runpod budget gate: routed to Agent37"
    local = W / f"jobs/runpod_suite_{tag}.sh"
    local.write_text(suite_script(waves))
    up = subprocess.run(["scp", "-i", KEY, "-P", str(rp["port"])] + SSH_OPTS + [str(local), str(SCRIPT),
                         f"root@{rp['host']}:/root/batch21/"], capture_output=True, text=True, timeout=120)
    if up.returncode != 0:
        compute_error(up.stderr)
        return False, up.stderr[-300:]
    rc, out, err = ssh(rp, f"cd /root/batch21 && rm -f exit_code && nohup bash runpod_suite_{tag}.sh > suite_{tag}.log 2>&1 < /dev/null & echo STARTED $!")
    if "STARTED" not in out:
        compute_error(out + err)
    return "STARTED" in out, (out + err)[-300:]


def runpod_cycle(state):
    rp = state["runpod"]
    rc, out, err = ssh(rp, "echo SSH_OK; pgrep -fc '[i]nverse_nearmiss_sweep.py' || true; "
                          "if [ -f /root/batch21/exit_code ]; then cat /root/batch21/exit_code; else echo none; fi; "
                          "ls -d /root/batch21/artifacts/wave* 2>/dev/null")
    info = {"pod_id": rp["pod_id"]}
    if rc != 0 or "SSH_OK" not in out:
        info["status"] = "pod_unreachable"
        info["detail"] = (err or out)[-200:]
        state["runpod_unreachable_since"] = state.get("runpod_unreachable_since") or now()
        return info
    state.pop("runpod_unreachable_since", None)
    lines = out.splitlines()
    try:
        nproc = int(lines[1].strip())
    except Exception:
        nproc = 0
    exit_code = lines[2].strip() if len(lines) > 2 else "none"
    waves_present = sorted(int(l.rsplit("wave", 1)[1]) for l in lines[3:] if "wave" in l and l.rsplit("wave", 1)[1].isdigit())
    info.update(running_procs=nproc, exit_code=exit_code, waves_present=waves_present)
    rc2, out2, _ = ssh(rp, "cd /root/batch21/artifacts 2>/dev/null && ls wave*/*/exit_code 2>/dev/null")
    finished = [l.strip() for l in out2.splitlines() if l.strip().endswith("exit_code")]
    for f in finished:
        parts = f.split("/")
        if len(parts) != 3:
            continue
        wave_dir, sport = parts[0], parts[1]
        key = f"runpod:{rp['pod_id']}:{wave_dir}/{sport}"
        if key in state["collected"]:
            continue
        local = W / "runpod_outputs" / wave_dir / sport
        if download_dir(rp, f"/root/batch21/artifacts/{wave_dir}/{sport}", local):
            s = None
            for sj in local.glob("summary_*.json"):
                s = jload(sj)
            if s:
                ledger_add(state, key, s, "runpod")
            else:
                state["collected"].append(key)
    if nproc > 0:
        info["status"] = "running"
        return info
    if compute_provider() != "runpod":
        info["status"] = "budget_routed_to_agent37"
        return info
    if exit_code == "0":
        w0 = int(state.get("next_runpod_wave", 9))
        waves = [w0, w0 + 1, w0 + 2]
        ok, detail = launch_suite(rp, waves, f"w{w0}")
        info["status"] = f"launched_waves_{waves}" if ok else "launch_failed"
        info["detail"] = detail
        if ok:
            state["next_runpod_wave"] = w0 + 3
            log(f"runpod launched waves {waves}")
        return info
    unfinished = []
    for w in waves_present:
        rc3, o3, _ = ssh(rp, f"ls /root/batch21/artifacts/wave{w}/*/exit_code 2>/dev/null | wc -l")
        if o3.strip() != "5":
            unfinished.append(w)
    if not unfinished:
        unfinished = [int(state.get("next_runpod_wave", 9))]
        state["next_runpod_wave"] = unfinished[0] + 1
    tag = "relaunch_" + "_".join(map(str, unfinished))
    tries = state["relaunches"].get(tag, 0)
    if tries >= 3:
        info["status"] = "relaunch_limit_reached"
        return info
    ok, detail = launch_suite(rp, unfinished, tag)
    state["relaunches"][tag] = tries + 1
    info["status"] = f"relaunched_{unfinished}" if ok else "relaunch_failed"
    info["detail"] = detail
    log(f"runpod relaunch {unfinished} ok={ok}")
    return info


def cycle():
    state = load_state()
    state["compute_provider"] = compute_provider()
    try:
        state["runpod_status"] = runpod_cycle(state)
    except Exception as e:
        state["runpod_status"] = {"error": repr(e)}
        log(f"runpod error {e!r}")
    try:
        state["agent37"] = agent37_cycle(state)
    except Exception as e:
        state["agent37"] = {"error": repr(e)}
        log(f"agent37 error {e!r}")
    save_state(state)
    return state


def main():
    lock = open(W / "watchdog.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("watchdog already running")
        return
    once = "--once" in sys.argv
    log("watchdog start")
    while True:
        s = cycle()
        if once:
            print(json.dumps({"agent37": s.get("agent37"), "runpod": s.get("runpod_status")}, indent=1))
            return
        time.sleep(INTERVAL)
        reload_if_changed(lock)


if __name__ == "__main__":
    main()
