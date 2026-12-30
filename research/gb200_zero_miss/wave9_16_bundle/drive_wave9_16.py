#!/usr/bin/env python3
"""Checkpointed driver for GB-200 waves 9-16 on Agent37 (research only)."""
import json, os, shutil, subprocess, sys, time
from datetime import datetime
from pathlib import Path

B = Path("/workspace/master-betting/research/gb200_zero_miss")
WB = B / "wave9_16_bundle"
RUNNER = "/workspace/master-betting/research/gb200_zero_miss/wave9_16_bundle/agent37_only_runner.py"  # Agent37 directly, no Runpod reroute
CKPT = B / "outputs/wave9_16_checkpoint.json"
FINAL = B / "outputs/agent37/wave9_16"
CHUNKS = B / "outputs/agent37/wave9_16_chunks"
LOG = B / "outputs/wave9_16_driver.log"
CHUNK = int(os.environ.get("CHUNK", "40"))
PARALLEL = int(os.environ.get("PARALLEL", "40"))
RUN_CAP = 10.0

def now():
    return datetime.now().strftime("%F %T PT")

def log(m):
    with open(LOG, "a") as f:
        f.write(f"[{now()}] {m}\n")
    print(f"[{now()}] {m}", flush=True)

manifest = json.load(open(WB / "gb200_wave9_16_slim.json"))["jobs"]
byname = {j["name"]: j for j in manifest}
order = [j["name"] for j in manifest]

def save(c):
    c["updated_pt"] = now()
    done = set(c["done"]); failed = set(c["failed"])
    c["pending"] = [n for n in order if n not in done and n not in failed]
    c["counts"] = {"done": len(done), "failed": len(failed), "pending": len(c["pending"]), "total": len(order)}
    tmp = CKPT.with_suffix(".tmp")
    tmp.write_text(json.dumps(c, indent=1))
    os.replace(tmp, CKPT)

def load():
    if CKPT.exists():
        return json.loads(CKPT.read_text())
    c = {"batch": "gb200_wave9_16", "done": [], "failed": [], "retried": [], "batches": [], "results": {}, "cost_usd": 0.0}
    # smoke results
    sm = B / "outputs/agent37/wave9_16_smoke/summary.json"
    if sm.exists():
        record_batch(c, "smoke", B / "outputs/agent37/wave9_16_smoke")
    save(c)
    return c

def record_batch(c, label, outdir):
    s = json.loads((outdir / "summary.json").read_text())
    entry = {"label": label, "batch_id": s.get("batch_id"), "output_dir": str(outdir), "runtime_seconds": s.get("runtime_seconds"),
             "cleanup_errors": s.get("cleanup_errors"), "succeeded": 0, "failed": 0, "cost_usd": 0.0, "finished_pt": now()}
    for j in s["jobs"]:
        name = j["name"]
        cost = float(j.get("estimated_cost_usd") or 0)
        entry["cost_usd"] += cost
        idx = "%03d" % j["index"]
        summ = list((outdir / idx / "output").glob("summary_*.json")) if (outdir / idx / "output").exists() else []
        ok = j.get("status") == "succeeded" and j.get("exit_code") == 0 and bool(summ)
        rec = {"status": j.get("status"), "exit_code": j.get("exit_code"), "job_seconds": j.get("job_seconds"),
               "runtime_seconds": j.get("runtime_seconds"), "cost_usd": cost, "deleted": j.get("deleted"),
               "batch_id": s.get("batch_id"), "src": str(outdir / idx), "error": j.get("error")}
        prev = c["results"].get(name)
        if prev and prev.get("ok"):
            continue
        rec["ok"] = ok
        c["results"][name] = rec
        if ok:
            entry["succeeded"] += 1
            if name not in c["done"]:
                c["done"].append(name)
            if name in c["failed"]:
                c["failed"].remove(name)
        else:
            entry["failed"] += 1
            if name not in c["failed"] and name not in c["done"]:
                c["failed"].append(name)
    entry["cost_usd"] = round(entry["cost_usd"], 6)
    c["batches"].append(entry)
    c["cost_usd"] = round(sum(b["cost_usd"] for b in c["batches"]), 6)
    return entry

def status():
    p = subprocess.run([sys.executable, RUNNER, "status"], capture_output=True, text=True, timeout=60)
    return json.loads(p.stdout)

def free_slots():
    st = status()
    vis = {}
    used_ram = 0.0; used_n = 0
    for i in st.get("instances", []):
        if i.get("status") not in ("deleted", "terminated"):
            vis[i["id"]] = float((i.get("resources") or {}).get("memory", 32))
    used_ram = sum(vis.values()); used_n = len(vis)
    # ledger reservations not visible as instances (pending creates / uncertain shards)
    try:
        led = json.loads(Path(os.path.expanduser("~/.local/state/agent37_fleet/ledger.json")).read_text())
        for b in led["batches"].values():
            if b.get("status") == "closed":
                continue
            mem = float(b["resources"]["memory"])
            unfin = [s for s in b["shards"].values() if not s.get("deleted")]
            hidden = [s for s in unfin if not (s.get("id") and s.get("id") in vis)]
            extra = min(len(hidden), max(0, int(b.get("workers") or 0) - sum(1 for s in unfin if s.get("id") in vis)))
            # uncertain shards with no id are always counted
            extra = max(extra, sum(1 for s in hidden if not s.get("id")))
            used_ram += extra * mem; used_n += extra
    except Exception as e:
        log(f"ledger read failed: {e!r}")
    ram_slots = int((200 - used_ram - 8) // 4)  # keep >= 8 GB margin
    n_slots = 50 - used_n - 2
    return max(0, min(PARALLEL, ram_slots, n_slots, 35)), used_ram, used_n, st

def run_chunk(c, names, label):
    CHUNKS.mkdir(parents=True, exist_ok=True)
    mpath = WB / f"chunk_{label}.json"
    mpath.write_text(json.dumps({"jobs": [byname[n] for n in names]}, indent=1))
    outdir = CHUNKS / label
    k = len(names)
    while True:
        slots, ur, un, st = free_slots()
        if slots >= min(k, 8):
            break
        log(f"{label}: waiting for capacity (slots={slots}, used_ram={ur}, active={un})")
        time.sleep(120)
    par = min(k, slots)
    if c["cost_usd"] + 0.01 * k > RUN_CAP:
        log(f"spend guard: cost {c['cost_usd']} + chunk would exceed {RUN_CAP}; stopping")
        c["stopped"] = "spend_guard"; save(c); sys.exit(3)
    cmd = [sys.executable, RUNNER, "run-batch", "--manifest", str(mpath), "--parallel", str(par), "--memory", "4",
           "--pip", "numpy", "--pip", "pandas", "--pip", "pyarrow", "--pip", "scipy", "--pip", "scikit-learn",
           "--timeout", "7200", "--total-budget", "75", "--max-cost", "3", "--output-dir", str(outdir)]
    log(f"{label}: launching {k} jobs parallel={par} (used_ram={ur}, active={un})")
    c.setdefault("running", {})[label] = {"jobs": names, "started_pt": now(), "output_dir": str(outdir)}
    save(c)
    with open(B / f"outputs/wave9_16_{label}.log", "w") as lf:
        rc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT).returncode
    c["running"].pop(label, None)
    refused = False
    if (outdir / "summary.json").exists():
        sj = json.loads((outdir / "summary.json").read_text())
        if sj.get("error") and all(j.get("status") == "not_started" for j in sj["jobs"]):
            refused = True
            c["batches"].append({"label": label, "batch_id": sj.get("batch_id"), "output_dir": str(outdir), "refused": sj.get("error"),
                                 "cost_usd": 0.0, "cleanup_errors": sj.get("cleanup_errors"), "finished_pt": now()})
            log(f"{label}: refused before start ({sj.get('error')}); jobs remain pending")
            save(c)
            time.sleep(120)
            return
    if (outdir / "summary.json").exists():
        e = record_batch(c, label, outdir)
        log(f"{label}: rc={rc} batch={e['batch_id']} ok={e['succeeded']} failed={e['failed']} cost={e['cost_usd']} cleanup_errors={e['cleanup_errors']} runtime={e['runtime_seconds']}")
    else:
        log(f"{label}: rc={rc} no summary.json; marking jobs failed")
        for n in names:
            if n not in c["done"] and n not in c["failed"]:
                c["failed"].append(n)
        c["batches"].append({"label": label, "batch_id": None, "rc": rc, "output_dir": str(outdir), "cost_usd": 0.0, "cleanup_errors": ["no summary"]})
    save(c)

def assemble(c):
    FINAL.mkdir(parents=True, exist_ok=True)
    n = 0
    for name in order:
        r = c["results"].get(name)
        if not r or not r.get("ok"):
            continue
        src = Path(r["src"]) / "output"
        dst = FINAL / name
        dst.mkdir(exist_ok=True)
        for f in src.iterdir():
            shutil.copy2(f, dst / f.name)
        n += 1
    link = B / "outputs/wave9_16"
    if not link.exists() and not link.is_symlink():
        link.symlink_to(Path("agent37/wave9_16"))
    return n

def main():
    c = load()
    global inflight
    inflight = set(json.loads(Path(sys.argv[1]).read_text())) if len(sys.argv) > 1 else set()
    log(f"driver start: {c['counts']} inflight_elsewhere={len(inflight)}")
    chunk_no = len([b for b in c["batches"] if b["label"].startswith("chunk")])
    while True:
        pend = [n for n in order if n not in set(c["done"]) and n not in set(c["failed"]) and n not in inflight]
        if not pend:
            break
        slots = 0
        while slots < 4:
            slots, ur, un, st = free_slots()
            if slots < 4:
                log(f"waiting for capacity (slots={slots}, reserved_ram={ur}, reserved_n={un})")
                time.sleep(90)
        chunk_no += 1
        run_chunk(c, pend[:min(CHUNK, slots)], f"chunk{chunk_no:02d}")
    while inflight - set(c["done"]):
        # wait for the externally running chunk to be recorded by the collector
        c = json.loads(CKPT.read_text())
        if inflight - set(c["done"]) - set(c["failed"]):
            log(f"waiting for in-flight chunk: {sorted(inflight - set(c['done']) - set(c['failed']))}")
            time.sleep(60)
        else:
            break
    # retry failed once, after a few minutes
    todo = [n for n in c["failed"] if n not in c["retried"]]
    if todo:
        log(f"retrying {len(todo)} failed jobs after 180 s: {todo}")
        time.sleep(180)
        c["retried"] += todo
        save(c)
        chunk_no += 1
        for k in range(0, len(todo), 30):
            run_chunk(c, todo[k:k+30], f"retry{chunk_no:02d}_{k//30}")
    n = assemble(c)
    c["assembled_jobs"] = n
    c["finished_pt"] = now()
    save(c)
    log(f"driver done: {c['counts']} assembled={n} cost={c['cost_usd']}")

if __name__ == "__main__":
    main()
