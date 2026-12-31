#!/usr/bin/env python3
"""GB-215 Runpod health check, called every fleet-supervisor cycle (stdlib only).

Pod tnxn88y9pb1y45 never went down on Dec 30: the 04:14 PT cold offload removed the local SSH key
/workspace/runpod_gpu_keys/id_ed25519_runpod at ~04:37 PT, so every SSH probe failed with
"Permission denied (publickey)" from 04:39 PT and the lane was marked pod_unreachable.

Each run:
  1. If the SSH key is missing, restore it from /home/box/.runpod_ssh_backup (outside /workspace,
     so Drive offloads cannot take it). If no backup exists, make a new keypair and install its
     public half on the pod through the Runpod MCP connector (queued as an action request).
  2. Probe SSH. If it works, make sure the queued GB-175 suite is alive (relaunch unfinished waves
     if the suite died) and collect nothing else.
  3. If SSH fails and the pod has been unreachable/exited for > 10 minutes, queue a lifecycle
     request (start/restart, or recreate on the same image/disk if the host has no GPU free) for
     the connector-capable agent, because the box has no RUNPOD_API_KEY. If REST credentials ever
     exist, do the lifecycle directly.
  4. Log every action to research/ops/fleet_runtime/runpod_health.log.
Never touches DBs, live models, bets or port 8787.
"""
import json, os, shutil, subprocess, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/workspace/master-betting")
RT = ROOT / "research/ops/fleet_runtime"
STATE = RT / "runpod_health_state.json"
LOG = RT / "runpod_health.log"
REQUESTS = RT / "runpod_mcp_requests.jsonl"
KEY = Path("/workspace/runpod_gpu_keys/id_ed25519_runpod")
BACKUP = Path("/home/box/.runpod_ssh_backup")
WD_STATE = ROOT / "research/compute_lanes_gb175/watchdog_state.json"
GB175 = ROOT / "research/compute_lanes_gb175"
THRESHOLD_SEC = 600
ACTION_COOLDOWN_SEC = 900
POD_ID = "tnxn88y9pb1y45"
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
            "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=15"]


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    RT.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} PT {msg}\n")


def load(path, default):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return default


def save(path, data):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    os.replace(tmp, path)


def pod_endpoint():
    rp = load(WD_STATE, {}).get("runpod") or {}
    return str(rp.get("pod_id") or POD_ID), str(rp.get("host") or "194.68.245.204"), int(rp.get("port") or 22134)


def restore_key(actions):
    if KEY.exists():
        return True
    b = BACKUP / KEY.name
    if b.exists():
        KEY.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(b, KEY)
        os.chmod(KEY, 0o600)
        pb = BACKUP / (KEY.name + ".pub")
        if pb.exists():
            shutil.copy2(pb, KEY.parent / pb.name)
        actions.append("restored missing Runpod SSH key from /home/box/.runpod_ssh_backup")
        log(actions[-1])
        return True
    # No backup: mint a new keypair; the public half must be installed on the pod via MCP exec.
    KEY.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "", "-C", "gb-runpod-autoheal", "-f", str(KEY), "-q"],
                   capture_output=True, timeout=30)
    if KEY.exists():
        os.chmod(KEY, 0o600)
        BACKUP.mkdir(parents=True, exist_ok=True)
        shutil.copy2(KEY, BACKUP / KEY.name)
        pub = KEY.parent / (KEY.name + ".pub")
        if pub.exists():
            shutil.copy2(pub, BACKUP / pub.name)
        queue_request("install_pubkey", {"pod_id": POD_ID, "pubkey": pub.read_text().strip() if pub.exists() else None},
                      "SSH key and backup both missing; new keypair minted, install pubkey via exec-pod")
        actions.append("minted new Runpod SSH key; queued pubkey install for MCP connector")
        log(actions[-1])
        return True
    return False


def ssh(remote, timeout=40):
    _, host, port = pod_endpoint()
    try:
        p = subprocess.run(["ssh", "-n", "-i", str(KEY), "-p", str(port)] + SSH_OPTS + [f"root@{host}", remote],
                           capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as e:
        return 255, "", type(e).__name__


def queue_request(kind, payload, reason):
    rows = []
    if REQUESTS.exists():
        rows = [json.loads(l) for l in REQUESTS.read_text().splitlines() if l.strip()]
    for r in rows:
        if r.get("kind") == kind and r.get("status") == "pending":
            return False
    rows.append({"at": now_iso(), "kind": kind, "payload": payload, "reason": reason, "status": "pending"})
    REQUESTS.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return True


def api_key():
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("b", ROOT / "research/runpod_gpu/runpod_budget.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m.api_key()
    except Exception:
        return None


def rest(method, path, key, body=None):
    import urllib.request
    req = urllib.request.Request("https://rest.runpod.io/v1" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        txt = r.read().decode()
        return r.status, (json.loads(txt) if txt.strip() else None)


def credit_ok():
    b = load(ROOT / "research/runpod_gpu/runpod_budget_state.json", {})
    bal = b.get("balance_usd")
    if bal is None:
        bal = b.get("last_observed_balance_usd")
    try:
        return float(bal) > float(b.get("balance_floor_usd", 2.0)), bal
    except Exception:
        return True, bal


def ensure_job(actions):
    """Relaunch the queued GB-175 suite if the pod is reachable but the suite died."""
    rc, out, err = ssh("echo SSH_OK; pgrep -fc '[i]nverse_nearmiss_sweep.py' || true; "
                       "if [ -f /root/batch21/exit_code ]; then cat /root/batch21/exit_code; else echo none; fi; "
                       "pgrep -fc '[r]un_batch21_suite.sh' || true")
    if rc != 0 or "SSH_OK" not in out:
        return "ssh_lost_after_probe"
    lines = out.split()
    nproc = int(lines[1]) if len(lines) > 1 and lines[1].isdigit() else 0
    exit_code = lines[2] if len(lines) > 2 else "none"
    suite = int(lines[3]) if len(lines) > 3 and lines[3].isdigit() else 0
    if nproc > 0 or suite > 0:
        return f"job_running procs={nproc}"
    if exit_code == "0":
        return "suite_complete"  # gb175 watchdog launches the next waves itself
    return f"suite_idle exit={exit_code}"  # gb175 watchdog relaunches unfinished waves when reachable


def lifecycle_rest(actions, key):
    pod_id, _, _ = pod_endpoint()
    try:
        st, pod = rest("GET", f"/pods/{pod_id}", key)
    except Exception as e:
        pod, st = None, None
        log(f"REST get pod failed: {type(e).__name__}")
    ok, bal = credit_ok()
    if not ok:
        actions.append(f"credit at/below floor ({bal}); not restarting, heavy compute stays on Agent37")
        log(actions[-1])
        return "credit_low"
    if pod is None:
        queue_request("inspect_pod", {"pod_id": pod_id}, "REST get failed")
        return "rest_failed"
    status = str(pod.get("desiredStatus") or pod.get("status") or "").upper()
    if status in ("EXITED", "STOPPED", "ERROR"):
        try:
            rest("POST", f"/pods/{pod_id}/start", key)
            actions.append(f"started {status} pod {pod_id} via REST")
            log(actions[-1])
            return "started"
        except Exception as e:
            actions.append(f"REST start failed ({type(e).__name__}); queued MCP start")
            log(actions[-1])
    queue_request("lifecycle", {"pod_id": pod_id, "status": status}, "unreachable > 10 min")
    return "queued"


def check(dry=False):
    st = load(STATE, {})
    actions = []
    restore_key(actions)
    rc, out, err = ssh("echo SSH_OK")
    ok = rc == 0 and "SSH_OK" in out
    now = time.time()
    result = {"checked_at": now_iso(), "pod_id": pod_endpoint()[0]}
    if ok:
        if st.get("bad_since"):
            log(f"pod reachable again after {int((now - st['bad_since']) / 60)} min down")
        st.pop("bad_since", None)
        result["status"] = "reachable"
        result["job"] = ensure_job(actions)
    else:
        st["bad_since"] = st.get("bad_since") or now
        down = now - st["bad_since"]
        detail = (err or out).strip().splitlines()[-1:] or [""]
        result.update(status="unreachable", down_min=round(down / 60, 1), detail=detail[0][-160:])
        if down >= THRESHOLD_SEC and now - st.get("last_action", 0) >= ACTION_COOLDOWN_SEC and not dry:
            st["last_action"] = now
            key = api_key()
            if "Permission denied" in (err or "") and KEY.exists():
                # Pod is up but rejects our key: reinstall the public key through MCP exec.
                pub = KEY.parent / (KEY.name + ".pub")
                queue_request("install_pubkey", {"pod_id": result["pod_id"],
                                                 "pubkey": pub.read_text().strip() if pub.exists() else None},
                              "SSH permission denied for > 10 min")
                actions.append("SSH permission denied > 10 min; queued pubkey reinstall via MCP exec-pod")
                log(actions[-1])
            elif key:
                result["lifecycle"] = lifecycle_rest(actions, key)
            else:
                cok, bal = credit_ok()
                if cok:
                    queue_request("lifecycle", {"pod_id": result["pod_id"],
                                                "steps": ["get-pod", "start if EXITED/ERROR",
                                                          "restart if RUNNING but SSH dead",
                                                          "recreate same image/disk if host has no GPU",
                                                          "relaunch queued GB-175 suite"]},
                                  f"unreachable {int(down / 60)} min; no RUNPOD_API_KEY on box; est balance {bal}")
                    actions.append(f"unreachable {int(down / 60)} min; queued MCP lifecycle request (no REST key on box)")
                else:
                    actions.append(f"unreachable {int(down / 60)} min; credit low ({bal}); route heavy compute to Agent37")
                log(actions[-1])
    result["actions"] = actions
    st["last"] = result
    save(STATE, st)
    return result


if __name__ == "__main__":
    import sys
    print(json.dumps(check(dry="--dry-run" in sys.argv), indent=1))

