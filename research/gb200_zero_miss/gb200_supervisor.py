#!/usr/bin/env python3
"""GB-200 self-refill supervisor (research only, stdlib only).

Every 300 s:
  Runpod pod tnxn88y9pb1y45: if no GB-200 worker (run_waves.sh) is running, collect finished outputs and
    launch the next block of 16 waves on spare cores (single-threaded BLAS, 32 parallel). Never touches the
    GB-175 inverse-nearmiss jobs. Does not stop the pod while GB-175 work is running.
  Agent37: the direct batch (waves 1-8) runs outside the shared daemon queue. When it has finished and the
    shared agent37_247 queue is empty, enqueue the next 8-wave GB-200 manifest (priority filename sorts first).
    Budget guard: stop enqueueing if estimated spend >= $70 or balance <= $5.
  Ledgers: append each collected summary once to multiple_testing_ledger_gb200.jsonl.
  LLM lanes: if fewer than 6 GB-200 prompts remain queued for Freebuff/OpenCode, add the next wave of prompts
    from prompts/index.json with a new wave suffix (re-test with fresh eyes), capped at 3 refills.
"""
import fcntl, json, os, shlex, subprocess, sys, time
from datetime import datetime
from pathlib import Path

ROOT = Path("/workspace/master-betting")
B = ROOT / "research/gb200_zero_miss"
STATE = B / "supervisor_state.json"
LOG = B / "supervisor.log"
LEDGER = B / "multiple_testing_ledger_gb200.jsonl"
KEY = "/workspace/runpod_gpu_keys/id_ed25519_runpod"
HOST, PORT = "194.68.245.204", "22134"
SSH = ["-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=20"]
A37_Q = ROOT / "research/freebuff_runs/fbq_agent37_247_work/queue"
SPORTS = ["NBA", "NHL", "NCAAB", "NFL", "NCAAF"]
THEMES = ["T1", "T2", "T3", "T4", "T5", "T6", "T7"]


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


def log(m):
    with open(LOG, "a") as f:
        f.write(f"[{datetime.now().strftime('%F %T')} PT] {m}\n")


def load():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"next_runpod_wave": 25, "next_agent37_wave": 9, "collected": [], "llm_refills": 0}


def save(s):
    s["updated_pt"] = datetime.now().strftime("%F %T")
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1))
    os.replace(tmp, STATE)


def ledger(s, key, path, lane):
    if key in s["collected"]:
        return
    try:
        d = json.loads(Path(path).read_text())
    except Exception:
        return
    s["collected"].append(key)
    with open(LEDGER, "a") as f:
        f.write(json.dumps({"recorded_pt": datetime.now().strftime("%F %T"), "lane": lane, "key": key, "theme": d.get("theme"),
                            "sport": d.get("sport"), "wave": d.get("wave"), "variants_tested": d.get("variants_tested"),
                            "disc_pass": d.get("variants_disc_pass"), "bh_pass": d.get("variants_bh_pass"),
                            "candidates": d.get("candidates"), "research_only": True}) + "\n")


def ssh(remote, timeout=90):
    try:
        p = subprocess.run(["ssh", "-n", "-i", KEY, "-p", PORT] + SSH + [f"root@{HOST}", remote], capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout
    except Exception as e:
        return 255, str(e)


def runpod(s):
    rc, out = ssh("echo OK; ps -eo args | grep -c '[r]un_waves.sh'; ps -eo args | grep -c '[i]nverse_nearmiss'; ls /root/gb200/exit_* 2>/dev/null; true")
    if rc != 0 or "OK" not in out:
        return {"status": "unreachable"}
    lines = out.splitlines()
    running = int(lines[1]); inverse = int(lines[2])
    # collect
    local = B / "outputs/runpod"
    local.mkdir(parents=True, exist_ok=True)
    subprocess.run(f"ssh -i {KEY} -p {PORT} {' '.join(SSH)} root@{HOST} 'cd /root/gb200/out && tar -cf - --ignore-failed-read $(find . -name \"summary_*.json\" -o -name \"ledger_*.csv\" -o -name \"candidates_*.csv\" -o -name \"frontier_*.csv\")' | tar -C {local} -xf -",
                   shell=True, capture_output=True, timeout=300)
    for sj in local.glob("*/summary_*.json"):
        ledger(s, f"runpod:{sj.parent.name}", sj, "runpod")
    info = {"gb200_running": running, "inverse_running": inverse, "collected": len(list(local.glob('*/summary_*.json')))}
    if running == 0 and compute_provider() != "runpod":
        info["action"] = "budget_routed_to_agent37"
        return info
    if running == 0:
        w0 = s["next_runpod_wave"]
        rc, o = ssh(f"cd /root/gb200 && rm -f exit_* && nohup bash run_waves.sh {w0} {w0+15} 32 > runpod_w{w0}.log 2>&1 < /dev/null & echo STARTED")
        if "STARTED" not in o:
            compute_error(o)
        if "STARTED" in o:
            s["next_runpod_wave"] = w0 + 16
            log(f"runpod launched waves {w0}-{w0+15}")
            info["action"] = f"launched {w0}-{w0+15}"
    return info


def manifest(w0, w1):
    jobs = []
    for w in range(w0, w1 + 1):
        for t in THEMES:
            for sp in SPORTS:
                if sp == "NCAAF" and t in ("T3", "T6"):
                    continue
                jobs.append({"name": f"{t}_{sp}_w{w}", "script": "gb200_sweep.py", "args": ["--theme", t, "--sport", sp, "--wave", str(w), "--boot", "2000"],
                             "inputs": ["inputs/fs_parlay_legs.parquet", "inputs/kalshi_legs_85_95.csv.gz", "inputs/real_legs_preholdout.jsonl", "inputs/live_states_preholdout.jsonl.gz"]})
    p = B / f"bundle/gb200_wave{w0}_{w1}.json"
    p.write_text(json.dumps({"jobs": jobs}, indent=1))
    return p, len(jobs)


def agent37(s):
    direct = B / "outputs/agent37/wave1_8/summary.json"
    info = {"direct_batch_done": direct.exists()}
    out = B / "outputs/agent37"
    for sj in out.glob("**/summary_T*.json"):
        ledger(s, f"agent37:{sj.relative_to(out)}", sj, "agent37")
    for d in out.glob("wave*"):
        summ = d / "summary.json"
        if summ.exists():
            try:
                js = json.loads(summ.read_text())
                info[d.name] = {k: js.get(k) for k in ("status", "succeeded", "failed", "jobs", "estimated_cost_usd") if k in js}
            except Exception:
                pass
    if not direct.exists():
        return info
    if compute_provider() == "runpod" and (s.get("runpod") or {}).get("status") != "unreachable":
        info["action"] = "standby_runpod_first"
        return info
    if list(A37_Q.glob("*gb200*.json")) or list((A37_Q.parent / "daemon_state/running").glob("*gb200*.json")):
        info["action"] = "gb200 batch queued_or_running"
        return info
    try:
        st = json.loads((A37_Q.parent / "daemon_state/daemon_state.json").read_text())
        spent = float(st.get("cycle_estimated_spend_usd") or 0)
        bal = float(st.get("last_balance_usd") or 0)
    except Exception:
        spent, bal = 0, 100
    if spent >= 70 or bal <= 5:
        info["action"] = "budget_stop"
        return info
    w0 = s["next_agent37_wave"]
    p, n = manifest(w0, w0 + 7)
    spec = {"batch_id": f"gb200_wave{w0}_{w0+7}", "manifest": str(p), "output_dir": str(out / f"wave{w0}_{w0+7}"),
            "parallel": 16, "memory": 4, "timeout": 3600, "total_budget": 75, "pip": ["numpy", "pandas", "pyarrow", "scipy", "scikit-learn"]}
    tmp = A37_Q / f".gb200_w{w0}.tmp"
    tmp.write_text(json.dumps(spec))
    os.replace(tmp, A37_Q / f"000_gb200_wave{w0}_{w0+7}.json")
    s["next_agent37_wave"] = w0 + 8
    info["action"] = f"enqueued waves {w0}-{w0+7} ({n} jobs)"
    log(info["action"])
    return info


def llm(s):
    sys.path.insert(0, str(ROOT / "research/freebuff_runs"))
    import queue_lock
    qdir = ROOT / "research/freebuff_runs/queue"
    pend = [p for p in qdir.glob("00_FBQ-GB200-*") if p.is_file()]
    info = {"gb200_prompts_waiting": len(pend)}
    if len(pend) >= 6 or s.get("llm_refills", 0) >= 3:
        return info
    idx = json.loads((B / "prompts/index.json").read_text())
    r = s.get("llm_refills", 0) + 1
    added = 0
    with queue_lock.locked() as q:
        ids = {i.get("id") for i in q["items"]}
        for it in idx:
            fid = f"00_FBQ-{it['id']}-R{r}"
            if fid in ids:
                continue
            fn = f"{fid}_{it['sport'].lower()}_{it['theme']}.txt"
            txt = (B / "prompts" / it["file"]).read_text()
            txt += (f"\nREFILL PASS {r}: read earlier GB-200 lane reports in research/gb200_zero_miss/lane_reports/ and the sweep ledgers in "
                    "research/gb200_zero_miss/outputs/, then test NEW variants or red-team the earlier candidates. Do not repeat identical tests.\n")
            (qdir / fn).write_text(txt)
            q["items"].append({"priority": 60, "source": "gb200_zero_miss", "id": fid, "status": "queued", "title": f"GB-200 refill {r} {it['theme']} {it['sport']}",
                               "prompt_file": f"research/freebuff_runs/queue/{fn}", "domain": it["sport"].lower(), "created_pt": datetime.now().strftime("%F %H:%M PT")})
            added += 1
        queue_lock.save(q)
    s["llm_refills"] = r
    info["action"] = f"refilled {added} prompts pass {r}"
    log(info["action"])
    return info


def main():
    lock = open(B / "supervisor.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("already running")
        return
    once = "--once" in sys.argv
    log("supervisor start")
    while True:
        s = load()
        for name, fn in (("runpod", runpod), ("agent37", agent37), ("llm", llm)):
            try:
                s[name] = fn(s)
            except Exception as e:
                s[name] = {"error": repr(e)}
                log(f"{name} error {e!r}")
        save(s)
        if once:
            print(json.dumps({k: s.get(k) for k in ("runpod", "agent37", "llm")}, indent=1))
            return
        time.sleep(300)
        reload_if_changed(lock)


if __name__ == "__main__":
    main()
