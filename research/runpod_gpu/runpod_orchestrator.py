#!/usr/bin/env python3
"""Reusable Runpod GPU batch orchestrator.

Two layers:

1. SSH transport (always available): keygen / pubkey / wait / probe / upload / start / poll / run /
   download against a pod's direct SSH endpoint (host + port from get-pod -> ssh.direct).

2. REST lifecycle (optional, used when a RUNPOD_API_KEY environment variable exists):
   create / list / get / terminate pods through https://rest.runpod.io/v1.
   When no API key is present on the box, pod lifecycle is driven through the Runpod MCP
   connector instead (create-pod, get-pod, delete-pod / pod-action terminate, list-pods, get-balance).
   This script never prints the API key.

Long multi-hour / multi-pod sweeps are the default design:
  sweep-plan   write a sweep manifest (one job per pod) from a JSON spec
  launch       create N pods (REST) with a hard stopAt deadline and record them in the manifest
  dispatch     upload payload + code to every pod in the manifest and start each job detached
  monitor      poll every pod's log until DONE / failure / wall-clock deadline
  collect      pull artifacts from every pod
  teardown     terminate every pod recorded in the manifest (REST) and verify none remain;
               without REST, prints the pod ids that the MCP connector must terminate
  watchdog     background loop that terminates manifest pods after a deadline even if the
               driver dies (REST only)

Examples
  python3 runpod_orchestrator.py keygen
  python3 runpod_orchestrator.py wait --host H --port P
  python3 runpod_orchestrator.py upload --host H --port P --src payload --dst /root/batch
  python3 runpod_orchestrator.py start --host H --port P --cmd "cd /root/batch && python3 -u run_gpu_batch.py --sweep --monthly"
  python3 runpod_orchestrator.py poll --host H --port P
  python3 runpod_orchestrator.py download --host H --port P --src /root/batch/artifacts --dst artifacts
  python3 runpod_orchestrator.py sweep-plan --spec sweep_spec.json --manifest sweep_manifest.json
"""
import argparse, json, os, shlex, subprocess, sys, time, urllib.request, urllib.error

DEFAULT_KEY = "/workspace/runpod_gpu_keys/id_ed25519_runpod"
REST = "https://rest.runpod.io/v1"
DEFAULT_IMAGE = "runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404"

# ----------------------------------------------------------------------------- ssh
def ssh_base(key, host, port):
    return ["ssh", "-n", "-i", key, "-p", str(port), "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=20",
            "-o", "ServerAliveInterval=30", "-o", "LogLevel=ERROR", f"root@{host}"]

def ssh_run(key, host, port, remote, timeout=120):
    return subprocess.run(ssh_base(key, host, port) + [remote], text=True, capture_output=True, timeout=timeout)

def wait_ssh(key, host, port, timeout=900):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = ssh_run(key, host, port, "echo SSH_OK", timeout=40)
            if "SSH_OK" in (r.stdout or ""):
                return True
        except Exception:
            pass
        time.sleep(8)
    return False

def upload(key, host, port, src, dst):
    if os.path.isdir(src):
        parent, base = os.path.split(os.path.abspath(src.rstrip("/")))
        p1 = subprocess.Popen(["tar", "-C", parent, "-cf", "-", base], stdout=subprocess.PIPE)
        p2 = subprocess.Popen(ssh_base(key, host, port) + [f"mkdir -p {shlex.quote(dst)} && tar -C {shlex.quote(dst)} -xf -"], stdin=p1.stdout)
        p1.stdout.close(); p2.communicate(); p1.wait()
        ok = p1.returncode == 0 and p2.returncode == 0
    else:
        ssh_run(key, host, port, f"mkdir -p {shlex.quote(os.path.dirname(dst) or '/')}")
        r = subprocess.run(["scp", "-i", key, "-P", str(port), "-o", "StrictHostKeyChecking=no", "-o",
                            "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR", src, f"root@{host}:{dst}"])
        ok = r.returncode == 0
    if not ok:
        raise RuntimeError(f"upload failed {src} -> {host}:{dst}")

def download(key, host, port, src, dst):
    os.makedirs(dst, exist_ok=True)
    p1 = subprocess.Popen(ssh_base(key, host, port) + [f"tar -C {shlex.quote(src)} -cf - ."], stdout=subprocess.PIPE)
    p2 = subprocess.Popen(["tar", "-C", dst, "-xf", "-"], stdin=p1.stdout)
    p1.stdout.close(); p2.communicate(); p1.wait()
    if p1.returncode or p2.returncode:
        raise RuntimeError(f"download failed {host}:{src}")

def start_detached(key, host, port, cmd, log):
    remote = f"nohup bash -c {shlex.quote(cmd)} > {shlex.quote(log)} 2>&1 < /dev/null & echo STARTED $!"
    r = ssh_run(key, host, port, remote, timeout=60)
    return (r.stdout or "").strip()

def job_status(key, host, port, log, pattern="run_gpu_batch.py"):
    remote = (f"tail -n 25 {shlex.quote(log)} 2>/dev/null; echo __RUNNING__=$(pgrep -fc {shlex.quote(pattern)} || true); "
              "echo __GPU__=$(nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader 2>/dev/null)")
    r = ssh_run(key, host, port, remote, timeout=60)
    out = r.stdout or ""
    running = None
    for line in out.splitlines():
        if line.startswith("__RUNNING__="):
            try:
                running = int(line.split("=", 1)[1].strip())
            except ValueError:
                running = None
    done = "DONE" in out.split("__RUNNING__")[0].splitlines()[-6:] or any(l.rstrip().endswith("DONE") for l in out.splitlines())
    failed = "Traceback" in out
    return {"running": running, "done": done, "failed": failed and not running, "tail": out}

# ----------------------------------------------------------------------------- REST lifecycle
def budget_module():
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runpod_budget.py")
    spec = importlib.util.spec_from_file_location("cos111_runpod_budget", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def api_key():
    return budget_module().api_key()


def require_runpod_budget():
    try:
        state = budget_module().get_state()
    except Exception:
        state = {"provider": "agent37", "reason": "check_error"}
    if state.get("provider") != "runpod":
        raise RuntimeError(
            "Runpod unavailable (%s); send this heavy job to Agent37 only via "
            "research/agent37_fleet/agent37_runner.py run-batch. Never run it locally."
            % state.get("reason", "check_error"))

def rest(method, path, body=None):
    key = api_key()
    if not key:
        raise RuntimeError("RUNPOD_API_KEY not set; use the Runpod MCP connector for pod lifecycle")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(REST + path, data=data, method=method,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            txt = resp.read().decode()
            return json.loads(txt) if txt.strip() else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"REST {method} {path} -> {e.code}: {e.read().decode()[:500]}")

def rest_list_pods():
    r = rest("GET", "/pods")
    return r if isinstance(r, list) else r.get("pods", r)

def rest_create_pod(name, gpu_id, hours, image=DEFAULT_IMAGE, disk=30, cloud="SECURE", fallback_gpus=None):
    require_runpod_budget()
    stop_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + hours * 3600))
    tried = []
    for g in [gpu_id] + list(fallback_gpus or []):
        body = {"name": name, "cloud": cloud, "gpu": {"id": g, "count": 1}, "image": image, "disk": disk,
                "ports": ["22/tcp"], "startSsh": True, "stopAt": stop_at}
        try:
            pod = rest("POST", "/pods", body)
            pod["_requested_gpu"] = g
            return pod
        except Exception as e:
            tried.append(f"{g}: {e}")
            if budget_module().report_error(str(e)):
                break
    require_runpod_budget()
    raise RuntimeError("could not place pod: " + " | ".join(tried))

def rest_terminate(pod_id):
    try:
        rest("DELETE", f"/pods/{pod_id}")
        return True
    except Exception as e:
        print(f"terminate {pod_id} failed: {e}", file=sys.stderr)
        return False

# ----------------------------------------------------------------------------- manifest helpers
def load_manifest(path):
    with open(path) as f:
        return json.load(f)

def save_manifest(path, m):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(m, f, indent=1)
    os.replace(tmp, path)

def cmd_sweep_plan(a):
    spec = json.load(open(a.spec))
    jobs = spec["jobs"]
    m = {"created": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "max_hours": spec.get("max_hours", 12),
         "gpu": spec.get("gpu", "NVIDIA A40"), "fallback_gpus": spec.get("fallback_gpus", ["NVIDIA RTX 4000 Ada Generation", "NVIDIA GeForce RTX 4090"]),
         "payload": spec.get("payload"), "code": spec.get("code", []), "remote_dir": spec.get("remote_dir", "/root/batch"),
         "jobs": [{"name": j["name"], "cmd": j["cmd"], "pod_id": None, "host": None, "port": None,
                   "status": "planned", "log": j.get("log", "/root/job.log")} for j in jobs]}
    save_manifest(a.manifest, m)
    print(json.dumps(m, indent=1))

def cmd_launch(a):
    m = load_manifest(a.manifest)
    for j in m["jobs"]:
        if j.get("pod_id"):
            continue
        pod = rest_create_pod(j["name"], m["gpu"], m["max_hours"], fallback_gpus=m.get("fallback_gpus"))
        j["pod_id"] = pod.get("id"); j["gpu_used"] = pod.get("_requested_gpu"); j["status"] = "created"
        save_manifest(a.manifest, m)
        print("created", j["name"], j["pod_id"], j["gpu_used"])

def refresh_endpoints(m):
    pods = {p["id"]: p for p in rest_list_pods()}
    for j in m["jobs"]:
        p = pods.get(j.get("pod_id"))
        if not p:
            continue
        ssh = (p.get("ssh") or {}).get("direct") or {}
        if ssh.get("host"):
            j["host"], j["port"] = ssh["host"], ssh["port"]

def cmd_dispatch(a):
    m = load_manifest(a.manifest)
    require_runpod_budget()
    if api_key():
        refresh_endpoints(m)
    for j in m["jobs"]:
        if not (j.get("host") and j.get("port")):
            print("no ssh endpoint for", j["name"], j.get("pod_id")); continue
        if not wait_ssh(a.key, j["host"], j["port"]):
            j["status"] = "ssh_timeout"; continue
        rd = m["remote_dir"]
        ssh_run(a.key, j["host"], j["port"], f"mkdir -p {shlex.quote(rd)}")
        if m.get("payload"):
            upload(a.key, j["host"], j["port"], m["payload"], rd)
        for c in m.get("code", []):
            upload(a.key, j["host"], j["port"], c, rd + "/" + os.path.basename(c))
        if a.pip:
            ssh_run(a.key, j["host"], j["port"], f"pip install -q --break-system-packages {a.pip}", timeout=900)
        print(j["name"], start_detached(a.key, j["host"], j["port"], j["cmd"], j["log"]))
        j["status"] = "running"; j["started"] = time.time()
        save_manifest(a.manifest, m)
    save_manifest(a.manifest, m)

def cmd_monitor(a):
    deadline = time.time() + a.timeout
    while True:
        m = load_manifest(a.manifest)
        pending = 0
        for j in m["jobs"]:
            if j["status"] in ("done", "failed"):
                continue
            if not (j.get("host") and j.get("port")):
                pending += 1; continue
            try:
                st = job_status(a.key, j["host"], j["port"], j["log"])
            except Exception as e:
                print(j["name"], "poll error", e); pending += 1; continue
            if st["done"] and not st["running"]:
                j["status"] = "done"
            elif st["failed"]:
                j["status"] = "failed"
            else:
                pending += 1
            print(time.strftime("%H:%M:%S"), j["name"], j["status"], "running_procs=", st["running"])
        save_manifest(a.manifest, m)
        if pending == 0 or time.time() > deadline:
            break
        time.sleep(a.interval)
    print(json.dumps({j["name"]: j["status"] for j in load_manifest(a.manifest)["jobs"]}))

def cmd_collect(a):
    m = load_manifest(a.manifest)
    for j in m["jobs"]:
        if not (j.get("host") and j.get("port")):
            continue
        dst = os.path.join(a.dst, j["name"])
        try:
            download(a.key, j["host"], j["port"], m["remote_dir"] + "/artifacts", dst)
            ssh_run(a.key, j["host"], j["port"], f"cp {shlex.quote(j['log'])} {m['remote_dir']}/artifacts/job.log 2>/dev/null || true")
            j["collected"] = dst
            print("collected", j["name"], "->", dst)
        except Exception as e:
            print("collect failed", j["name"], e)
    save_manifest(a.manifest, m)

def teardown_manifest(path):
    m = load_manifest(path)
    ids = [j["pod_id"] for j in m["jobs"] if j.get("pod_id")]
    if not api_key():
        print("MCP_TERMINATE_REQUIRED " + json.dumps(ids))
        return ids
    for pid in ids:
        rest_terminate(pid)
    time.sleep(5)
    remaining = [p["id"] for p in rest_list_pods() if p.get("id") in ids]
    print("remaining_manifest_pods", json.dumps(remaining))
    for j in m["jobs"]:
        if j.get("pod_id") and j["pod_id"] not in remaining:
            j["status"] = "terminated"
    save_manifest(path, m)
    return remaining

def cmd_watchdog(a):
    """Detach: terminate manifest pods after --deadline-hours (REST only)."""
    if not api_key():
        print("watchdog needs RUNPOD_API_KEY; otherwise rely on pod stopAt + MCP terminate")
        return
    pid = os.fork()
    if pid > 0:
        print("watchdog pid", pid); return
    os.setsid()
    time.sleep(a.deadline_hours * 3600)
    teardown_manifest(a.manifest)
    os._exit(0)

# ----------------------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key", default=DEFAULT_KEY)
    sub = ap.add_subparsers(dest="sub", required=True)
    sub.add_parser("keygen"); sub.add_parser("pubkey")
    for name in ["wait", "probe", "upload", "run", "start", "poll", "download"]:
        s = sub.add_parser(name)
        s.add_argument("--host", required=True); s.add_argument("--port", required=True, type=int)
        if name == "wait":
            s.add_argument("--timeout", type=int, default=900)
        if name in ("upload", "download"):
            s.add_argument("--src", required=True); s.add_argument("--dst", required=True)
        if name in ("run", "start"):
            s.add_argument("--cmd", required=True)
        if name == "run":
            s.add_argument("--timeout", type=int, default=6 * 3600)
        if name in ("start", "poll"):
            s.add_argument("--log", default="/root/job.log")
    for name in ["sweep-plan", "launch", "dispatch", "monitor", "collect", "teardown", "watchdog"]:
        s = sub.add_parser(name)
        s.add_argument("--manifest", default="sweep_manifest.json")
        if name == "sweep-plan":
            s.add_argument("--spec", required=True)
        if name == "dispatch":
            s.add_argument("--pip", default="xgboost lightgbm catboost scikit-learn pandas pyarrow")
        if name == "monitor":
            s.add_argument("--timeout", type=int, default=12 * 3600)
            s.add_argument("--interval", type=int, default=120)
        if name == "collect":
            s.add_argument("--dst", default="artifacts")
        if name == "watchdog":
            s.add_argument("--deadline-hours", type=float, default=12)
    a = ap.parse_args()

    if a.sub == "keygen":
        os.makedirs(os.path.dirname(a.key), exist_ok=True)
        if not os.path.exists(a.key):
            subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "", "-C", "gb-runpod", "-f", a.key, "-q"], check=True)
        os.chmod(a.key, 0o600)
        print(open(a.key + ".pub").read().strip())
    elif a.sub == "pubkey":
        print(open(a.key + ".pub").read().strip())
    elif a.sub == "wait":
        ok = wait_ssh(a.key, a.host, a.port, a.timeout)
        print("SSH_READY" if ok else "SSH_TIMEOUT"); sys.exit(0 if ok else 2)
    elif a.sub == "probe":
        r = ssh_run(a.key, a.host, a.port, "nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv; python3 -V; "
                    "python3 -c \"import torch;print('torch',torch.__version__,torch.cuda.is_available())\"; "
                    "pip list 2>/dev/null | grep -i -E '^(xgboost|lightgbm|catboost|scikit-learn|pandas|pyarrow|cupy)'; nproc")
        print(r.stdout, r.stderr)
    elif a.sub == "upload":
        upload(a.key, a.host, a.port, a.src, a.dst); print("UPLOAD_OK")
    elif a.sub == "download":
        download(a.key, a.host, a.port, a.src, a.dst); print("DOWNLOAD_OK", sorted(os.listdir(a.dst)))
    elif a.sub == "run":
        try:
            r = ssh_run(a.key, a.host, a.port, a.cmd, timeout=a.timeout)
        except subprocess.TimeoutExpired:
            print("REMOTE_TIMEOUT"); sys.exit(3)
        sys.stdout.write(r.stdout); sys.stderr.write(r.stderr)
        print(f"REMOTE_EXIT={r.returncode}"); sys.exit(r.returncode)
    elif a.sub == "start":
        print(start_detached(a.key, a.host, a.port, a.cmd, a.log))
    elif a.sub == "poll":
        st = job_status(a.key, a.host, a.port, a.log)
        print(st["tail"]); print({k: st[k] for k in ("running", "done", "failed")})
    elif a.sub == "sweep-plan":
        cmd_sweep_plan(a)
    elif a.sub == "launch":
        cmd_launch(a)
    elif a.sub == "dispatch":
        cmd_dispatch(a)
    elif a.sub == "monitor":
        cmd_monitor(a)
    elif a.sub == "collect":
        cmd_collect(a)
    elif a.sub == "teardown":
        teardown_manifest(a.manifest)
    elif a.sub == "watchdog":
        cmd_watchdog(a)

if __name__ == "__main__":
    main()
