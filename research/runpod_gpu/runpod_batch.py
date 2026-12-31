#!/usr/bin/env python3
"""Execute Agent37-format heavy batches on the existing shared Runpod pod (CoS-111).

Never creates pods and never runs research jobs locally.
"""
from __future__ import annotations

import copy, hashlib, importlib.util, io, json, os, shlex, shutil, signal, subprocess
import sys, tarfile, tempfile, threading, time, uuid
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


REMOTE_CONTROLLER = r'''
import concurrent.futures, importlib.metadata, json, os, re, shutil, signal, subprocess
import sys, tarfile, threading, time
from pathlib import Path, PurePosixPath

base = Path(sys.argv[1]).resolve()
cfg = json.loads((base / "config.json").read_text())
lock = threading.Lock()
cancel = threading.Event()
state = {str(i): {"status": "not_started"} for i in range(len(cfg["jobs"]))}

def save():
    with lock:
        tmp = base / "status.tmp"
        tmp.write_text(json.dumps(state))
        tmp.replace(base / "status.json")

def update(i, **kw):
    with lock:
        state[str(i)].update(kw)
        tmp = base / "status.tmp"
        tmp.write_text(json.dumps(state))
        tmp.replace(base / "status.json")

def stopping():
    if (base / "cancel").exists():
        cancel.set()
    try:
        if time.time() - (base / "heartbeat").stat().st_mtime > 1800:
            cancel.set()
    except OSError:
        cancel.set()
    return cancel.is_set()

def watchdog():
    while True:
        if stopping():
            return
        time.sleep(2)

def run(cmd, cwd, env, out, err, deadline):
    p = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=out, stderr=err, start_new_session=True)
    code = None
    while code is None:
        code = p.poll()
        if code is not None:
            return code
        if stopping() or time.time() >= deadline:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()
            return 130 if cancel.is_set() else 124
        time.sleep(0.5)

def clean_env():
    env = os.environ.copy()
    for k in list(env):
        if re.search(r"(API_KEY|SECRET|TOKEN|PASSWORD|PRIVATE_KEY)", k, re.I):
            env.pop(k, None)
    env.update(PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[k] = "1"
    return env

python = "/root/batch21/venv/bin/python" if os.path.exists("/root/batch21/venv/bin/python") else sys.executable
env_base = clean_env()
setup_error = None
packages = []
for pkg in cfg.get("pip", []):
    name = re.split(r"[\[<>=!~]", pkg)[0]
    check = ("import importlib.metadata as m,sys\n"
             "try:\n v=m.version(sys.argv[1])\n"
             "except m.PackageNotFoundError:\n sys.exit(1)\n"
             "if sys.argv[2] != sys.argv[1]:\n"
             " try:\n  from packaging.requirements import Requirement\n"
             " except ImportError:\n  sys.exit(1)\n"
             " if not Requirement(sys.argv[2]).specifier.contains(v,prereleases=True): sys.exit(1)\n")
    try:
        ok = subprocess.run([python, "-c", check, name, pkg], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=20).returncode == 0
    except Exception:
        ok = False
    if not ok:
        packages.append(pkg)

if packages:
    deps = base / "deps"
    deps.mkdir(exist_ok=True)
    with open(base / "setup.log", "wb") as log:
        if shutil.which("uv"):
            cmd = ["uv", "pip", "install", "--python", python, "--target", str(deps)] + packages
        else:
            cmd = [python, "-m", "pip", "install", "--disable-pip-version-check", "--target", str(deps)] + packages
        rc = run(cmd, base, env_base, log, log, time.time() + min(cfg["timeout"], 1800))
    if rc:
        setup_error = (base / "setup.log").read_text(errors="replace")[-1000:] or "Dependency installation failed"
    else:
        env_base["PYTHONPATH"] = str(deps)

def job(i):
    if stopping():
        update(i, status="cancelled")
        return
    if (base / "stop_new").exists():
        return
    if setup_error:
        update(i, status="failed", error="Dependency installation failed: " + setup_error)
        return
    # Wait briefly for memory on the shared pod rather than overloading it.
    while not stopping() and not (base / "stop_new").exists():
        try:
            mem = {l.split(":")[0]: int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if ":" in l}
            if mem.get("MemAvailable", 10**9) >= 2 * 1024 * 1024:
                break
        except Exception:
            break
        time.sleep(5)
    if stopping():
        update(i, status="cancelled")
        return
    with lock:
        if (base / "stop_new").exists():
            return
        state[str(i)].update(status="running")
    update(i, status="running")
    j = cfg["jobs"][i]
    root = base / "jobs" / ("%03d" % i)
    started = time.time()
    code, error = 1, None
    try:
        for d in ("job", "output", "control"):
            (root / d).mkdir(parents=True, exist_ok=True)
        with tarfile.open(base / "bundles" / j["bundle"], "r:gz") as t:
            for m in t:
                rel = PurePosixPath(m.name)
                if not m.isfile() or rel.is_absolute() or ".." in rel.parts:
                    raise RuntimeError("Unsafe input archive member")
                target = root / "job" / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                with t.extractfile(m) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
        env = env_base.copy()
        env.update({
            "AGENT37_OUTPUT_DIR": str(root / "output"),
            "AGENT37_INPUT_DIR": str(root / "job"),
            "AGENT37_SHARD_INDEX": str(i),
            "AGENT37_SHARD_COUNT": str(len(cfg["jobs"])),
            "AGENT37_JOB_NAME": j["name"],
            "COMPUTE_PROVIDER": "runpod",
        })
        with open(root / "control/stdout.log", "wb") as out, open(root / "control/stderr.log", "wb") as err:
            code = run([python, str(root / "job" / j["script"])] + j["args"], root / "job", env,
                       out, err, time.time() + cfg["timeout"])
        seconds = round(time.time() - started, 3)
        (root / "control/done.json").write_text(json.dumps({"exit_code": code, "seconds": seconds}))
        total = 0
        archive = base / "results" / ("%03d.tar.gz" % i)
        with tarfile.open(archive, "w:gz") as t:
            for folder, prefix in ((root / "output", "output"), (root / "control", "logs")):
                for current, dirs, files in os.walk(folder, followlinks=False):
                    for name in sorted(files):
                        p = Path(current) / name
                        if p.is_symlink() or not p.is_file():
                            raise RuntimeError("Unsupported output file: " + str(p))
                        total += p.stat().st_size
                        if total > cfg["max_transfer"]:
                            raise RuntimeError("Output exceeds 100 MB")
                        t.add(p, arcname=str(Path(prefix) / p.relative_to(folder)), recursive=False)
        shutil.rmtree(root, ignore_errors=True)
        update(i, status="done", exit_code=code, job_seconds=seconds)
    except Exception as e:
        error = "%s: %s" % (type(e).__name__, e)
        update(i, status="failed", error=error, job_seconds=round(time.time() - started, 3))

def on_signal(sig, frame):
    cancel.set()

signal.signal(signal.SIGTERM, on_signal)
save()
threading.Thread(target=watchdog, daemon=True).start()
try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=cfg["workers"]) as pool:
        list(pool.map(job, range(len(cfg["jobs"]))))
finally:
    save()
    (base / "finished").write_text("1")
'''


class RemoteError(RuntimeError):
    pass


def add_bytes(tar, name, data):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = 0o600
    tar.addfile(info, io.BytesIO(data))


def extract_results(archive, destination, key):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    total = 0
    secret = key.encode()
    with tarfile.open(fileobj=archive, mode="r:gz") as tar:
        for member in tar:
            rel = PurePosixPath(member.name)
            if rel.is_absolute() or ".." in rel.parts or not rel.parts:
                raise RemoteError("Unsafe path in result archive.")
            if member.isdir():
                continue
            if not member.isfile():
                raise RemoteError("Non-regular file in result archive.")
            total += member.size
            if total > 200 * 1024 * 1024:
                raise RemoteError("Extracted results exceed size limit.")
            target = destination.joinpath(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as src, open(target, "xb") as dst:
                buf = b""
                keep = max(0, len(secret) - 1)
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    buf += chunk
                    if secret:
                        buf = buf.replace(secret, b"[REDACTED]")
                    cut = len(buf) - keep
                    if cut > 0:
                        dst.write(buf[:cut])
                        buf = buf[cut:]
                if secret:
                    buf = buf.replace(secret, b"[REDACTED]")
                dst.write(buf)


def run(agent, client, args, jobs, bundles, workers, budget):
    """Return (summary, fallback_indices). summary is written by the caller."""
    batch = uuid.uuid4().hex
    output = Path(args.output_dir).expanduser().resolve() if args.output_dir else agent.STATE / "results" / batch
    if agent.protected(output):
        raise agent.FleetError("Refusing to write results to a protected path.")
    if output.exists():
        raise FileExistsError(str(output))

    rp = budget.pod()
    remote = "/root/cos111_routed/" + batch
    qremote = shlex.quote(remote)
    started = time.time()
    budget_info = budget.get_state()
    rate = float(budget_info.get("spend_per_hour_usd") or 0)

    def ssh(command, timeout=60, stdin=None, stdout=None):
        cmd = budget.ssh_command(rp) + [command]
        try:
            p = subprocess.run(cmd, stdin=stdin if stdin is not None else subprocess.DEVNULL,
                               stdout=stdout if stdout is not None else subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as e:
            raise RemoteError("Runpod SSH " + type(e).__name__) from None
        if p.returncode:
            err = (p.stderr or b"").decode(errors="replace")[-500:]
            raise RemoteError(client.redact(err or "Runpod SSH failed"))
        return p.stdout or b""

    # Prepare and upload before creating local results. A failure here can safely
    # send the entire batch to Agent37.
    try:
        with tempfile.TemporaryFile() as f:
            unique = {}
            entries = []
            with tarfile.open(fileobj=f, mode="w") as tar:
                for i, (j, (script, payload)) in enumerate(zip(jobs, bundles)):
                    digest = hashlib.sha256(payload).hexdigest()
                    if digest not in unique:
                        name = "%d.tar.gz" % len(unique)
                        unique[digest] = name
                        add_bytes(tar, "bundles/" + name, payload)
                    entries.append({"name": j["name"], "script": script, "args": j["args"],
                                    "bundle": unique[digest]})
                config = {"jobs": entries, "workers": min(workers, 32), "pip": args.pip,
                          "timeout": args.timeout, "max_transfer": agent.MAX_TRANSFER}
                add_bytes(tar, "config.json", json.dumps(config).encode())
                add_bytes(tar, "controller.py", REMOTE_CONTROLLER.encode())
                add_bytes(tar, "heartbeat", b"")
            f.seek(0)
            ssh("umask 077; mkdir -p %s/results %s/jobs && tar -xf - -C %s" %
                (qremote, qremote, qremote), timeout=300, stdin=f)
    except RemoteError as e:
        budget.report_error(str(e))
        print("CoS-111: Runpod upload failed; sending batch to Agent37: " + str(e), file=sys.stderr, flush=True)
        try:
            ssh("rm -rf -- " + qremote, timeout=15)
        except RemoteError:
            pass
        return None, list(range(len(jobs)))

    # A switch may have happened while uploading.
    current = budget.get_state()
    if current.get("provider") != "runpod":
        try:
            ssh("rm -rf -- " + qremote, timeout=15)
        except RemoteError:
            pass
        return None, list(range(len(jobs)))

    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    results = [{"index": i, "name": j["name"], "status": "not_started", "provider": "runpod"}
               for i, j in enumerate(jobs)]
    errors = []
    interrupted = None
    lost = False
    stop_new = False
    finished = False
    previous_signals = {}

    def on_signal(sig, frame):
        raise KeyboardInterrupt("Received signal %s" % sig)

    def collect(i, remote_result):
        dest = output / ("%03d" % i)
        with tempfile.TemporaryFile() as f:
            path = "%s/results/%03d.tar.gz" % (remote, i)
            ssh("cat -- " + shlex.quote(path), timeout=300, stdout=f)
            f.seek(0)
            extract_results(f, dest, client._key)
        code = int(remote_result["exit_code"])
        results[i].update(status="succeeded" if code == 0 else "failed", exit_code=code,
                          job_seconds=remote_result.get("job_seconds"), pod_id=rp["pod_id"], deleted=True)
        try:
            ssh("rm -f -- " + shlex.quote("%s/results/%03d.tar.gz" % (remote, i)), timeout=20)
        except RemoteError:
            pass

    try:
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                previous_signals[sig] = signal.signal(sig, on_signal)
        try:
            ssh("cd %s && touch heartbeat && (nohup python3 controller.py %s > controller.log 2>&1 < /dev/null & echo $! > controller.pid)" %
                (qremote, qremote), timeout=30)
        except RemoteError as e:
            budget.report_error(str(e))
            print("CoS-111: Runpod start response uncertain; checking status.", file=sys.stderr, flush=True)

        failures = 0
        polls = 0
        last_status = {}
        while True:
            try:
                raw = ssh("touch %s/heartbeat; if [ -f %s/finished ]; then echo FINISHED; else echo ACTIVE; fi; "
                          "if [ -f %s/status.json ]; then cat %s/status.json; else echo '{}'; fi" %
                          (qremote, qremote, qremote, qremote), timeout=30).decode()
                head, _, body = raw.partition("\n")
                last_status = json.loads(body or "{}")
                for key, item in last_status.items():
                    i = int(key)
                    if results[i]["status"] != "not_started":
                        continue
                    if item.get("status") == "done":
                        collect(i, item)
                    elif item.get("status") in ("failed", "cancelled"):
                        results[i].update(status="failed", error=client.redact(item.get("error", item["status"])))
                failures = 0
                if head == "FINISHED":
                    # The controller writes status before marking finished. Poll once more
                    # only if a status snapshot raced with completion.
                    if any(r["status"] == "not_started" and
                           (last_status.get(str(i)) or {}).get("status") in ("running", "done", "failed", "cancelled")
                           for i, r in enumerate(results)):
                        time.sleep(1)
                        continue
                    finished = True
                    break
                polls += 1
                if polls >= 3 and not last_status:
                    raise RemoteError("Runpod controller did not start")
                cur = budget.get_state()
                elapsed_cost = (time.time() - started) / 3600.0 * rate
                over_batch = args.max_cost is not None and elapsed_cost >= args.max_cost
                if (cur.get("provider") != "runpod" or over_batch) and not stop_new:
                    # If only the balance check is temporarily failing, still move
                    # unstarted work to Agent37 as required by the budget gate.
                    ssh("touch %s/stop_new" % qremote, timeout=20)
                    stop_new = True
                    print("CoS-111: stopping new Runpod shards; remaining work will go to Agent37.",
                          file=sys.stderr, flush=True)
                if over_batch:
                    ssh("touch %s/cancel" % qremote, timeout=20)
                    if "Runpod batch exceeded --max-cost." not in errors:
                        errors.append("Runpod batch exceeded --max-cost.")
            except RemoteError as e:
                failures += 1
                budget.report_error(str(e))
                print("CoS-111: " + str(e), file=sys.stderr, flush=True)
                if failures >= 3:
                    lost = True
                    # Try to stop this batch only, to avoid duplicate execution.
                    try:
                        ssh("touch %s/cancel" % qremote, timeout=15)
                    except RemoteError:
                        pass
                    break
                # Retrying an already-started batch must not start a second controller.
            time.sleep(max(5.0, float(args.poll_interval)))
    except BaseException as e:
        interrupted = e
        try:
            ssh("touch %s/cancel" % qremote, timeout=15)
        except RemoteError:
            pass
    finally:
        for sig in previous_signals:
            signal.signal(sig, signal.SIG_IGN)
        if finished:
            try:
                ssh("rm -rf -- " + qremote, timeout=30)
            except RemoteError as e:
                errors.append("Runpod cleanup: " + str(e))
        for sig, handler in previous_signals.items():
            signal.signal(sig, handler)

    pending = []
    for i, r in enumerate(results):
        if r["status"] == "not_started":
            if interrupted is None and (lost or stop_new):
                pending.append(i)
            elif interrupted is not None:
                r.update(status="cancelled")
            else:
                r.update(status="failed", error="Runpod job did not start.")

    elapsed = time.time() - started
    summary = {"batch_id": batch, "provider": "runpod", "pod_id": rp["pod_id"],
               "output_dir": str(output), "runtime_seconds": round(elapsed, 3),
               "estimated_cost_usd": round(elapsed / 3600.0 * rate, 6),
               "success": False, "jobs": results, "cleanup_errors": []}
    if errors:
        summary["errors"] = errors
    if interrupted is not None:
        summary["error"] = client.redact("%s: %s" % (type(interrupted).__name__, interrupted))
    if lost:
        summary["runpod_lost"] = True
    return summary, pending


def dispatch(agent, client, args, jobs, bundles, workers, fallback):
    budget = load_module("cos111_runpod_budget", HERE / "runpod_budget.py")
    try:
        state = budget.get_state()
    except Exception as e:
        state = {"provider": "agent37", "reason": "check_error", "error": type(e).__name__}
    provider = state.get("provider", "agent37")
    if args.dry_run:
        if provider == "runpod":
            return {"dry_run": True, "provider": "runpod", "jobs": len(jobs),
                    "parallel": min(workers, 32), "pod_id": budget.pod()["pod_id"],
                    "budget_reason": state.get("reason"), "runpod_balance_usd": state.get("balance_usd"),
                    "balance_estimated": bool(state.get("estimated"))}
        result = fallback(client, args)
        result["provider"] = "agent37"
        result["budget_reason"] = state.get("reason")
        return result
    if provider != "runpod":
        result = fallback(client, args)
        result["provider"] = "agent37"
        agent.atomic_json(Path(result["output_dir"]) / "summary.json", result)
        return result

    summary, pending = run(agent, client, args, jobs, bundles, workers, budget)
    if summary is None:
        result = fallback(client, args)
        result["provider"] = "agent37"
        result["fallback_from"] = "runpod"
        agent.atomic_json(Path(result["output_dir"]) / "summary.json", result)
        return result

    output = Path(summary["output_dir"])
    try:
        import sys as _tsys
        from pathlib import Path as _TPath
        _troot = str(_TPath(__file__).resolve().parents[2])
        if _troot not in _tsys.path:
            _tsys.path.append(_troot)
        from research.telemetry.lane_hooks import emit_batch_compute
        emit_batch_compute("runpod", dict(summary, _telemetry_skip=list(pending)))
        # Jobs handed to Agent37 are recorded by the Agent37 runner.
    except Exception:
        pass
    if pending:
        with tempfile.TemporaryDirectory(prefix="cos111-fallback-", dir=str(output.parent)) as tmp:
            fb = copy.copy(args)
            manifest = Path(tmp) / "manifest.json"
            fb_output = Path(tmp) / "results"
            manifest.write_text(json.dumps({"jobs": [
                {"name": jobs[i]["name"], "script": str(Path(jobs[i]["script"]).expanduser().absolute()),
                 "args": jobs[i]["args"], "inputs": [str(Path(p).expanduser().absolute()) for p in jobs[i]["inputs"]]}
                for i in pending]}))
            fb.manifest = str(manifest)
            fb.script = None
            fb.input = []
            fb.args = []
            fb.parallel = max(1, min(workers, len(pending)))
            fb.output_dir = str(fb_output)
            fb._cos111_shard_map = list(pending)
            fb._cos111_shard_count = len(jobs)
            try:
                fr = fallback(client, fb)
            except Exception as e:
                fr = {"success": False, "jobs": [], "cleanup_errors": [],
                      "error": client.redact("%s: %s" % (type(e).__name__, e))}
            by_index = {r["index"]: r for r in fr.get("jobs", [])}
            for k, i in enumerate(pending):
                src = fb_output / ("%03d" % k)
                if src.exists():
                    shutil.move(str(src), str(output / ("%03d" % i)))
                r = dict(by_index.get(k) or {"name": jobs[i]["name"], "status": "failed",
                                             "error": fr.get("error", "Agent37 fallback did not run")})
                r.update(index=i, provider="agent37")
                summary["jobs"][i] = r
            summary["provider"] = "runpod+agent37"
            summary["cleanup_errors"].extend(fr.get("cleanup_errors") or [])
            if fr.get("error"):
                summary["errors"] = list(summary.get("errors") or []) + [fr["error"]]

    summary["success"] = (not summary.get("error") and not summary.get("errors") and
                          not summary["cleanup_errors"] and
                          all(r["status"] == "succeeded" and r.get("deleted") for r in summary["jobs"]))
    agent.atomic_json(output / "summary.json", summary)
    return summary
