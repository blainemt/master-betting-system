#!/usr/bin/env python3
"""Ephemeral, budget-limited Agent37 sandbox fleet for offline research jobs."""
from __future__ import annotations

import argparse
import base64
import concurrent.futures
import contextlib
import fcntl
import hashlib
import io
import json
import math
import os
import pwd
import re
import shlex
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path, PurePosixPath

HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)
KEY_FILE = Path("/home/box/.agent37_api_key")
STATE = HOME / ".local" / "state" / "agent37_fleet"
CONTROL = "https://api.agent37.com/v1"
SANDBOX = "https://sandbox.agent37.app/v1"
OWNER = "master-betting-agent37-fleet"
MAX_RAM_GB = 200
MAX_INSTANCES = 50
HARD_CAP_USD = 75.0
FUNDED_BUDGET_USD = 56.0
GRACE_SECONDS = 300
SHAPES = {4: (2, 12, 4), 8: (4, 20, 6), 16: (4, 40, 12), 32: (4, 80, 24)}
MULTIPLIERS = {"default": 1.0, "performance": 4.0, "vm": 2.5}
INACTIVE = {"sleeping", "stopped", "failed"}
CHUNK = 48 * 1024  # Stay below Linux's per-argument command-size limit.
MAX_TRANSFER = 100 * 1024 * 1024
REMOTE = "/home/node/agent37-job"


class FleetError(RuntimeError):
    pass


class APIError(FleetError):
    def __init__(self, status, message):
        super().__init__(f"HTTP {status}: {message}" if status else message)
        self.status = status


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_key():
    try:
        fd = os.open(KEY_FILE, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "r") as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                raise FleetError("API key file must be a regular file owned by the current user.")
            if info.st_mode & 0o077:
                raise FleetError("API key file permissions are too broad; expected chmod 600.")
            key = f.read().strip()
    except OSError as e:
        raise FleetError(f"Cannot read API key file ({type(e).__name__}).") from None
    if not re.fullmatch(r"sk_live_[A-Za-z0-9_-]+", key):
        raise FleetError("API key file does not contain a valid Agent37 key.")
    return key


class Client:
    def __init__(self):
        self._key = read_key()
        self._opener = urllib.request.build_opener(NoRedirect())

    def redact(self, value):
        return str(value).replace(self._key, "[REDACTED]")

    def request(self, method, path, body=None, *, sandbox=False, headers=None,
                timeout=60, retry=None):
        h = {"User-Agent": "agent37-fleet/1.0", "Accept": "application/json"}
        if sandbox:
            h["X-Agent37-Key"] = self._key
        else:
            h["Authorization"] = "Bearer " + self._key
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        url = (SANDBOX if sandbox else CONTROL) + path
        attempts = 4 if (method == "GET" if retry is None else retry) else 1
        for attempt in range(attempts):
            try:
                req = urllib.request.Request(url, data=data, headers=h, method=method)
                with self._opener.open(req, timeout=timeout) as r:
                    raw = r.read()
                return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                detail = self.redact(e.read(2000).decode("utf-8", "replace"))
                err = APIError(e.code, detail)
                transient = e.code in (429, 500, 502, 503, 504) or (
                    e.code == 409 and "try_again" in detail)
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
                err = APIError(0, self.redact(f"{type(e).__name__}: {e}"))
                transient = True
            if attempt + 1 >= attempts or not transient:
                raise err from None
            time.sleep(min(2 ** attempt, 8))
        raise FleetError("Request failed.")

    def instances(self):
        data = self.request("GET", "/instances")
        if not isinstance(data, dict) or not isinstance(data.get("data"), list):
            raise FleetError("Unexpected instance-list response; refusing to continue.")
        if data.get("has_more") or data.get("next_cursor"):
            raise FleetError("Unexpected paginated instance list; refusing to continue.")
        return [i for i in data["data"] if i.get("status") != "deleted"]

    def billing(self):
        b = self.request("GET", "/billing")
        for k in ("balance_usd", "memory_limit_gb", "tier"):
            if not isinstance(b.get(k), (int, float)) or not math.isfinite(b[k]):
                raise FleetError(f"Billing response is missing a valid {k}.")
        return b

    @staticmethod
    def ident(instance_id):
        if not isinstance(instance_id, str) or not re.fullmatch(r"[a-z0-9]+", instance_id):
            raise FleetError("Invalid instance ID.")
        return instance_id

    def execute(self, instance_id, command, *, background=False, check=True):
        body = {"command": command, "name": uuid.uuid4().hex}
        if background:
            body["background"] = True
        result = self.request("POST", f"/instances/{self.ident(instance_id)}/exec",
                              body, sandbox=True, timeout=60, retry=True)
        if background:
            if not isinstance(result.get("pid"), int):
                raise FleetError("Background execution did not return a process ID.")
            return result
        if result.get("truncated"):
            raise FleetError("Sandbox command output was truncated.")
        if check and result.get("exit_code") != 0:
            raise FleetError(self.redact(
                f"Sandbox command failed ({result.get('exit_code')}): "
                f"{result.get('stderr', '')[-2000:]} {result.get('stdout', '')[-1000:]}"))
        return result

    def python(self, instance_id, code, **kwargs):
        encoded = base64.b64encode(code.encode()).decode()
        return self.execute(
            instance_id,
            "python3 -c " + shlex.quote(
                "import base64;exec(base64.b64decode('" + encoded + "'))"),
            **kwargs)

    def upload(self, instance_id, data, remote, check_deadline=lambda: None):
        self.execute(instance_id, f"mkdir -p {REMOTE}/job {REMOTE}/output {REMOTE}/control && : > {shlex.quote(remote)}")
        for offset in range(0, len(data), CHUNK):
            check_deadline()
            encoded = base64.b64encode(data[offset:offset + CHUNK]).decode()
            self.execute(instance_id,
                         f"printf '%s' '{encoded}' | base64 -d >> {shlex.quote(remote)}")
        digest = hashlib.sha256(data).hexdigest()
        result = self.python(instance_id,
            f"import hashlib; print(hashlib.sha256(open({remote!r},'rb').read()).hexdigest())")
        if result["stdout"].strip() != digest:
            raise FleetError("Uploaded archive checksum mismatch.")

    def download(self, instance_id, remote, check_deadline=lambda: None):
        meta = self.python(instance_id,
            "import os,hashlib,json\n"
            f"p={remote!r}\n"
            "data=open(p,'rb').read()\n"
            "print(json.dumps({'size':len(data),'sha256':hashlib.sha256(data).hexdigest()}))")
        info = json.loads(meta["stdout"])
        if info["size"] > MAX_TRANSFER:
            raise FleetError("Result archive exceeds the 100 MB transfer limit.")
        chunks = []
        size = 192 * 1024
        for offset in range(0, info["size"], size):
            check_deadline()
            r = self.python(instance_id,
                "import base64\n"
                f"f=open({remote!r},'rb')\n"
                f"f.seek({offset})\n"
                f"print(base64.b64encode(f.read({size})).decode())")
            chunks.append(base64.b64decode(r["stdout"].strip(), validate=True))
        data = b"".join(chunks)
        if len(data) != info["size"] or hashlib.sha256(data).hexdigest() != info["sha256"]:
            raise FleetError("Downloaded archive checksum mismatch.")
        return data

    def destroy(self, instance_id, stop=False):
        iid = self.ident(instance_id)
        last = None
        for attempt in range(3):
            try:
                if stop:
                    current = self.request("GET", f"/instances/{iid}")
                    if current.get("status") != "stopped":
                        self.request("POST", f"/instances/{iid}/stop")
                else:
                    self.request("DELETE", f"/instances/{iid}")
            except APIError as e:
                if e.status != 404:
                    last = e
            for _ in range(5):
                try:
                    current = self.request("GET", f"/instances/{iid}", retry=False)
                    if current.get("status") == "deleted":
                        return "deleted"
                    if stop and current.get("status") == "stopped":
                        return "stopped"
                except APIError as e:
                    if e.status == 404:
                        return "deleted"
                    last = e
                time.sleep(1)
            time.sleep(attempt + 1)
        if not stop:
            with contextlib.suppress(Exception):
                self.request("POST", f"/instances/{iid}/stop")
        raise FleetError(self.redact(f"Could not verify {'stop' if stop else 'deletion'} of {iid}: {last or 'still present'}"))


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)


class Store:
    def __init__(self):
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        (STATE / "owners").mkdir(exist_ok=True, mode=0o700)
        self.path = STATE / "ledger.json"
        self.local = threading.RLock()

    @contextlib.contextmanager
    def transaction(self, save=True):
        with self.local:
            with open(STATE / "fleet.lock", "a+") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                try:
                    if self.path.exists():
                        try:
                            data = json.loads(self.path.read_text())
                            if data.get("version") != 1 or not isinstance(data.get("batches"), dict):
                                raise ValueError("invalid ledger")
                        except (ValueError, OSError) as e:
                            raise FleetError("Fleet ledger is unreadable; refusing to reset spending history.") from e
                    else:
                        data = {"version": 1, "batches": {}}
                    yield data
                    if save:
                        atomic_json(self.path, data)
                finally:
                    fcntl.flock(lock, fcntl.LOCK_UN)

    def owner_path(self, batch):
        if not re.fullmatch(r"[a-f0-9]{32}", batch):
            raise FleetError("Invalid batch ID.")
        return STATE / "owners" / (batch + ".lock")

    def owner_alive(self, batch):
        p = self.owner_path(batch)
        if not p.exists():
            return False
        with open(p, "a+") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(f, fcntl.LOCK_UN)
            return False


def managed(instance):
    meta = instance.get("metadata") or {}
    return isinstance(meta, dict) and meta.get("managed_by") == OWNER


def rate_per_minute(resources, kind="default"):
    cpu = float(resources.get("cpu", 4))
    memory = float(resources.get("memory", 32))
    disk = float(resources.get("disk", 24))
    monthly = (cpu * 0.80 + memory * 0.70) * MULTIPLIERS.get(kind, 4.0) + disk * 0.08
    return monthly / 730 / 60


def shard_cost(shard, now=None):
    if not shard.get("attempted"):
        return 0.0
    end = shard.get("ended") or now or time.time()
    elapsed = max(0, end - shard["started"])
    return (math.ceil(elapsed / 60) + 1) * shard["rate"]


def totals(data):
    spent = reserved = 0.0
    for b in data["batches"].values():
        actual = sum(shard_cost(s) for s in b["shards"].values())
        spent += actual
        if b["status"] != "closed":
            reserved += max(0.0, b["reserved_usd"] - actual)
    return spent, reserved


def finite_positive(value):
    v = float(value)
    if not math.isfinite(v) or v <= 0:
        raise argparse.ArgumentTypeError("must be a finite positive number")
    return v


def protected(path):
    p = Path(path)
    name = p.name.lower()
    if name in {"master.db", "pm.db", "snapshots.db"} or re.search(
            r"(master\.db|pm\.db|snapshots\.db)(-(wal|shm|journal))?$", name):
        return True
    if name.endswith(("-wal", "-shm")):
        return True
    if name in {".agent37_api_key", ".env", "id_rsa", "id_ed25519"} or name.startswith(".env."):
        return True
    return False


def check_local(path):
    p = Path(path).expanduser()
    if p.is_symlink():
        raise FleetError(f"Refusing to upload symlink: {p}")
    resolved = p.resolve()
    if protected(p) or protected(resolved) or resolved == KEY_FILE.resolve():
        raise FleetError(f"Refusing to upload protected database or credential file: {p}")
    if not resolved.exists():
        raise FleetError(f"Input does not exist: {p}")
    return resolved


def bundle_job(job, key):
    files = {}
    total = 0

    def add(path, arc):
        nonlocal total
        p = check_local(path)
        if not p.is_file():
            raise FleetError(f"Not a regular file: {p}")
        if arc in files:
            raise FleetError(f"Duplicate upload path: {arc}")
        total += p.stat().st_size
        if total > MAX_TRANSFER:
            raise FleetError("Job inputs exceed the 100 MB transfer limit.")
        content = p.read_bytes()
        if key.encode() in content:
            raise FleetError(f"Refusing to upload a file containing the Agent37 API key: {p}")
        files[arc] = content

    script = check_local(job["script"])
    if script.suffix != ".py":
        raise FleetError("The job script must be a .py file.")
    add(Path(job["script"]).expanduser(), script.name)
    for item in job.get("inputs", []):
        original = Path(item).expanduser()
        p = check_local(original)
        if p.is_dir():
            for root, dirs, names in os.walk(p, followlinks=False):
                for d in dirs:
                    check_local(Path(root) / d)
                for n in names:
                    child = Path(root) / n
                    add(child, str(PurePosixPath(p.name) / child.relative_to(p).as_posix()))
        else:
            add(original, p.name)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, content in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size = len(content)
            info.mode = 0o600
            tar.addfile(info, io.BytesIO(content))
    return script.name, buf.getvalue()


def safe_extract(data, destination, key):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    total = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar:
            rel = PurePosixPath(member.name)
            if rel.is_absolute() or ".." in rel.parts or not rel.parts:
                raise FleetError("Unsafe path in result archive.")
            if member.isdir():
                continue
            if not member.isfile():
                raise FleetError("Non-regular file in result archive.")
            total += member.size
            if total > MAX_TRANSFER * 2:
                raise FleetError("Extracted results exceed size limit.")
            target = destination.joinpath(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            content = tar.extractfile(member).read()
            if key.encode() in content:
                content = content.replace(key.encode(), b"[REDACTED]")
            with open(target, "xb") as f:
                f.write(content)


REMOTE_WRAPPER = r'''
import json, os, shutil, signal, subprocess, sys, time, tarfile
from pathlib import Path

root = Path("/home/node/agent37-job")
cfg = json.loads((root / "control/config.json").read_text())
deadline = time.monotonic() + cfg["timeout"]
code = 1
started = time.time()

def run(cmd, env, log, errors=None):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise subprocess.TimeoutExpired(cmd, cfg["timeout"])
    p = subprocess.Popen(cmd, cwd=root / "job", env=env, stdout=log,
                         stderr=log if errors is None else errors, start_new_session=True)
    try:
        return p.wait(timeout=remaining)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
        raise

try:
    with open(root / "control/stdout.log", "wb") as out, open(root / "control/stderr.log", "wb") as err:
        env = os.environ.copy()
        env.update(cfg["env"])
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            packages = cfg.get("pip", [])
            if packages:
                deps = root / "deps"
                deps.mkdir(exist_ok=True)
                if shutil.which("uv"):
                    cmd = ["uv", "pip", "install", "--python", sys.executable,
                           "--target", str(deps)] + packages
                else:
                    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                           "--target", str(deps)] + packages
                rc = run(cmd, env, err)
                if rc and shutil.which("uv"):
                    rc = run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                              "--target", str(deps)] + packages, env, err)
                if rc:
                    raise RuntimeError("Dependency installation failed with exit code %s" % rc)
                env["PYTHONPATH"] = str(deps)
            code = run([sys.executable, str(root / "job" / cfg["script"])] + cfg["args"], env, out, err)
        except subprocess.TimeoutExpired:
            code = 124
            err.write(b"\nJob exceeded its timeout.\n")
        except Exception as e:
            code = 1
            err.write(("\n%s: %s\n" % (type(e).__name__, e)).encode())
finally:
    result = {"exit_code": code, "seconds": time.time() - started}
    tmp = root / "control/done.tmp"
    tmp.write_text(json.dumps(result))
    tmp.replace(root / "control/done.json")
'''

def matches(instance, batch, index):
    m = instance.get("metadata") or {}
    return managed(instance) and m.get("batch") == batch and str(m.get("shard")) == str(index)


def reconcile_shard(client, store, batch, index, stop=False):
    """Remove one shard, including a create whose response may have been lost."""
    with store.transaction(save=False) as data:
        shard = dict(data["batches"][batch]["shards"][str(index)])
    if shard.get("deleted") or not shard.get("attempted"):
        return
    ids = set([shard["id"]] if shard.get("id") else [])
    ambiguous = not shard.get("id") and not shard.get("create_rejected")
    if ambiguous:
        # A timed-out create can appear shortly after the client loses its connection.
        for attempt in range(4):
            found = [i for i in client.instances() if matches(i, batch, index)]
            ids.update(i["id"] for i in found)
            if found:
                break
            if attempt < 3:
                time.sleep(2)
    for iid in ids:
        outcome = client.destroy(iid, stop=stop)
        if outcome == "stopped":
            with store.transaction() as data:
                data["batches"][batch]["shards"][str(index)]["stopped"] = True
            return
    if ids:
        remaining = {i["id"] for i in client.instances()}
        if ids & remaining:
            raise FleetError("Deleted instance is still present in the instance list.")
    with store.transaction() as data:
        s = data["batches"][batch]["shards"][str(index)]
        if ambiguous and not ids:
            # Keep the reservation: the provider may still finish an uncertain create.
            s["uncertain"] = True
            return
        s["deleted"] = True
        s["uncertain"] = False
        s["ended"] = time.time()
        if s.get("create_rejected"):
            s["attempted"] = False


def close_batch(store, batch):
    with store.transaction() as data:
        b = data["batches"][batch]
        pending = [s for s in b["shards"].values() if s.get("attempted") and not s.get("deleted")]
        if not pending:
            b["status"] = "closed"
            b["closed"] = time.time()
        return not pending


def cleanup_batch(client, store, batch, stop=False):
    errors = []
    with store.transaction(save=False) as data:
        b = data["batches"].get(batch)
        if b is None:
            return [f"Unknown batch {batch}"]
        indexes = list(b["shards"])
    # Recover instances recorded only on the provider side.
    try:
        for inst in client.instances():
            if managed(inst) and (inst.get("metadata") or {}).get("batch") == batch:
                idx = str(inst["metadata"].get("shard"))
                if idx in indexes:
                    with store.transaction() as data:
                        s = data["batches"][batch]["shards"][idx]
                        if not s.get("id"):
                            s["id"] = inst["id"]
                        elif s["id"] != inst["id"]:
                            client.destroy(inst["id"], stop=stop)
                        if s.get("deleted"):
                            s["deleted"] = False
                            s.pop("ended", None)
                else:
                    client.destroy(inst["id"], stop=stop)
    except Exception as e:
        errors.append(client.redact(e))

    def one(idx):
        try:
            reconcile_shard(client, store, batch, idx, stop=stop)
        except Exception as e:
            return client.redact(e)
        return None

    if indexes:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(MAX_INSTANCES, len(indexes))) as pool:
            errors.extend(e for e in pool.map(one, indexes) if e)
    if not close_batch(store, batch):
        errors.append(f"Batch {batch} still has instances or uncertain creations; run cleanup again.")
    return errors


def load_jobs(args):
    if args.manifest:
        if args.script:
            raise FleetError("Use either --script or --manifest, not both.")
        manifest = Path(args.manifest).expanduser().resolve()
        check_local(manifest)
        spec = json.loads(manifest.read_text())
        entries = spec.get("jobs") if isinstance(spec, dict) else None
        if not isinstance(entries, list) or not entries:
            raise FleetError("Manifest must contain a non-empty 'jobs' list.")
        jobs = []
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict) or not isinstance(entry.get("script"), str):
                raise FleetError(f"Manifest job {i} needs a script.")
            def resolve(p):
                q = Path(p).expanduser()
                return str(q if q.is_absolute() else manifest.parent / q)
            job_args = entry.get("args", [])
            inputs = entry.get("inputs", [])
            if not isinstance(job_args, list) or not all(isinstance(x, str) for x in job_args):
                raise FleetError("Manifest job args must be a list of strings.")
            if not isinstance(inputs, list) or not all(isinstance(x, str) for x in inputs):
                raise FleetError("Manifest job inputs must be a list of paths.")
            jobs.append({"name": str(entry.get("name", f"job-{i}")),
                         "script": resolve(entry["script"]),
                         "args": job_args,
                         "inputs": list(args.input) + [resolve(p) for p in inputs]})
        return jobs
    if not args.script:
        raise FleetError("Provide --script or --manifest.")
    script_args = list(args.args or [])
    if script_args[:1] == ["--"]:
        script_args = script_args[1:]
    return [{"name": f"shard-{i}", "script": str(Path(args.script).expanduser()),
             "args": script_args, "inputs": list(args.input)} for i in range(args.parallel)]


def plan_resources(args):
    if args.memory not in SHAPES:
        raise FleetError("Memory must be 4, 8, 16, or 32 GB.")
    cpu, max_disk, default_disk = SHAPES[args.memory]
    disk = default_disk if args.disk is None else args.disk
    if args.type != "default":
        max_disk = 60 if args.memory == 4 else 100
    if not 2 <= disk <= max_disk:
        raise FleetError(f"Disk must be between 2 and {max_disk} GB for this shape.")
    return {"cpu": cpu, "memory": args.memory, "disk": disk}


def admit(client, store, batch, jobs, workers, resources, args):
    rate = rate_per_minute(resources, args.type)
    lifetime = args.timeout + GRACE_SECONDS
    per_job = (math.ceil(lifetime / 60) + 1) * rate
    reserve = per_job * len(jobs)
    if args.max_cost is not None and reserve > args.max_cost:
        raise FleetError("Worst-case batch cost $%.4f exceeds --max-cost $%.2f." % (reserve, args.max_cost))
    with store.transaction(save=not args.dry_run) as data:
        billing = client.billing()
        instances = client.instances()
        if billing.get("past_due"):
            raise FleetError("Agent37 workspace is past due.")
        limit = min(MAX_RAM_GB, int(billing["memory_limit_gb"]))
        visible = {i["id"]: i for i in instances}
        used = 0.0
        count = 0
        for i in instances:
            if i.get("status") not in INACTIVE:
                used += float((i.get("resources") or {}).get("memory", 32))
                count += 1

        # Reserve capacity for admitted batches that have not created every worker yet.
        for b in data["batches"].values():
            if b["status"] == "closed":
                continue
            active_visible = 0
            unfinished = 0
            for s in b["shards"].values():
                if not s.get("deleted"):
                    unfinished += 1
                inst = visible.get(s.get("id"))
                if inst is not None and inst.get("status") not in INACTIVE:
                    active_visible += 1
            missing = max(0, min(b["workers"], unfinished) - active_visible)
            used += missing * b["resources"]["memory"]
            count += missing

        requested = workers * resources["memory"]
        if used + requested > limit or count + workers > MAX_INSTANCES:
            raise FleetError(
                f"Concurrency limit: {used:g} GB / {count} sandboxes already reserved; "
                f"request needs {requested:g} GB / {workers}; limit is {limit} GB / {MAX_INSTANCES}.")

        spent, reserved = totals(data)
        balance = float(billing["balance_usd"])
        spent_effective = max(spent, FUNDED_BUDGET_USD - balance)
        budget = min(args.total_budget, HARD_CAP_USD)
        if spent_effective + reserved + reserve > budget + 1e-9:
            raise FleetError("Spend limit: $%.4f spent + $%.4f reserved + $%.4f requested exceeds $%.2f."
                             % (spent_effective, reserved, reserve, budget))

        tracked = {s.get("id") for b in data["batches"].values() if b["status"] != "closed"
                   for s in b["shards"].values() if not s.get("deleted")}
        external = sum(rate_per_minute(i.get("resources") or {}, i.get("type", "default"))
                       * math.ceil(lifetime / 60)
                       for i in instances if i["id"] not in tracked)
        daily = rate * 24 * 60
        if reserve + reserved + external > balance or daily > balance:
            raise FleetError("Insufficient available wallet balance for this batch and existing reservations.")

        plan = {"jobs": len(jobs), "parallel": workers, "resources": resources,
                "type": args.type, "requested_ram_gb": requested,
                "existing_reserved_ram_gb": used, "ram_limit_gb": limit,
                "worst_case_cost_usd": round(reserve, 6),
                "cumulative_spent_estimate_usd": round(spent_effective, 6),
                "budget_usd": budget, "hard_cap_usd": HARD_CAP_USD,
                "balance_usd": balance, "tier": billing["tier"]}
        if not args.dry_run:
            data["batches"][batch] = {
                "status": "active", "created": time.time(), "pid": os.getpid(),
                "reserved_usd": reserve, "workers": workers, "resources": resources,
                "type": args.type, "timeout": args.timeout,
                "shards": {str(i): {"attempted": False, "deleted": False, "rate": rate}
                           for i in range(len(jobs))}}
        return plan


def run_batch(client, args):
    if args.parallel is None:
        args.parallel = MAX_INSTANCES if args.manifest else 1
    if not 1 <= args.parallel <= MAX_INSTANCES:
        raise FleetError(f"--parallel must be between 1 and {MAX_INSTANCES}.")
    if not 10 <= args.timeout <= 604800:
        raise FleetError("--timeout must be between 10 and 604800 seconds.")
    if args.total_budget > HARD_CAP_USD:
        raise FleetError("--total-budget cannot exceed the $75 hard cap.")
    for package in args.pip:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.\-\[\],<>=!~]*", package):
            raise FleetError(f"Invalid package specification: {package}")
    resources = plan_resources(args)
    jobs = load_jobs(args)
    workers = min(args.parallel, len(jobs))
    bundles = []
    cache = {}
    for job in jobs:
        cache_key = (job["script"], tuple(job["inputs"]))
        if cache_key not in cache:
            cache[cache_key] = bundle_job(job, client._key)
        bundles.append(cache[cache_key])
        if any(client._key in a for a in job["args"]):
            raise FleetError("Refusing to send the Agent37 API key to a sandbox.")

    # CoS-111 (Dec 29 2026, 11:23 PM PT): heavy compute uses Runpod first,
    # then Agent37 only when Runpod is exhausted or unavailable.
    if not getattr(args, "_cos111_agent37_only", False):
        import copy
        import importlib.util
        helper = Path("/workspace/master-betting/research/runpod_gpu/runpod_batch.py")
        if helper.is_file():
            spec = importlib.util.spec_from_file_location("cos111_runpod_batch", str(helper))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            def agent37_fallback(c, a):
                a = copy.copy(a)
                a._cos111_agent37_only = True
                return run_batch(c, a)

            return module.dispatch(sys.modules[__name__], client, args, jobs, bundles, workers, agent37_fallback)
        print("CoS-111: Runpod routing helper missing; using Agent37 fallback.", file=sys.stderr, flush=True)

    store = Store()
    batch = uuid.uuid4().hex
    if args.dry_run:
        return {"dry_run": True, **admit(client, store, batch, jobs, workers, resources, args)}

    output = Path(args.output_dir).expanduser().resolve() if args.output_dir else STATE / "results" / batch
    if protected(output):
        raise FleetError("Refusing to write results to a protected path.")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    owner = open(store.owner_path(batch), "a+")
    fcntl.flock(owner, fcntl.LOCK_EX)
    cancel = threading.Event()
    results = [{"index": i, "name": j["name"], "status": "not_started"} for i, j in enumerate(jobs)]
    started = time.time()
    admitted = False
    pool = None
    cleanup_errors = []
    interrupted = None

    def log(message):
        print(client.redact(message), file=sys.stderr, flush=True)

    def worker(index):
        if cancel.is_set():
            return
        job = jobs[index]
        result = results[index]
        shard_start = time.time()
        deadline = time.monotonic() + args.timeout
        dest = output / f"{index:03d}"
        dest.mkdir()

        def check():
            if cancel.is_set():
                raise FleetError("Batch cancelled.")
            if time.monotonic() >= deadline:
                raise FleetError("Sandbox job exceeded its timeout.")

        def check_download():
            if time.monotonic() >= deadline + 120:
                raise FleetError("Result download exceeded its grace period.")

        try:
            check()
            now = time.time()
            with store.transaction() as data:
                s = data["batches"][batch]["shards"][str(index)]
                s.update(attempted=True, started=now, deadline=now + args.timeout + 180)
            body = {
                "template": "agent37-base", "type": args.type, "resources": resources,
                "name": f"a37fleet-{batch[:12]}-{index}",
                "metadata": {"managed_by": OWNER, "batch": batch, "shard": str(index)},
                "auto_sleep": True, "idle_timeout_seconds": 300,
                "auto_delete_seconds": 3600,
            }
            try:
                inst = client.request("POST", "/instances", body,
                                      headers={"Idempotency-Key": f"{batch}-{index}"},
                                      timeout=120, retry=False)
            except APIError as e:
                if e.status in {400, 401, 402, 403, 404, 409, 413, 422, 429} or (
                        e.status == 503 and "no_capacity" in str(e)):
                    with store.transaction() as data:
                        data["batches"][batch]["shards"][str(index)]["create_rejected"] = True
                raise
            iid = client.ident(inst.get("id"))
            result["instance_id"] = iid
            with store.transaction() as data:
                data["batches"][batch]["shards"][str(index)]["id"] = iid
            log(f"[{index}] created {iid}")

            while inst.get("status") != "running":
                check()
                if inst.get("status") in {"failed", "deleted", "stopped"}:
                    raise FleetError(f"Instance entered state {inst.get('status')}.")
                time.sleep(2)
                inst = client.request("GET", f"/instances/{iid}")
            actual = inst.get("resources") or {}
            result["resources"] = actual
            if any(actual.get(k) != resources[k] for k in ("cpu", "memory", "disk")):
                raise FleetError(f"Provider returned unexpected resources: {actual}")

            script_name, payload = bundles[index]
            for attempt in range(10):
                check()
                try:
                    client.execute(iid, "true")
                    break
                except APIError as e:
                    if attempt == 9 or e.status not in {0, 404, 409, 429, 502, 503, 504}:
                        raise
                    time.sleep(2)
            client.upload(iid, payload, f"{REMOTE}/control/input.tar.gz", check)
            check()
            remaining = max(1, int(deadline - time.monotonic()))
            config = {
                "script": script_name, "args": job["args"], "pip": args.pip,
                "timeout": remaining,
                "env": {
                    "AGENT37_OUTPUT_DIR": f"{REMOTE}/output",
                    "AGENT37_INPUT_DIR": f"{REMOTE}/job",
                    "AGENT37_SHARD_INDEX": str(getattr(args, "_cos111_shard_map", range(len(jobs)))[index]),
                    "AGENT37_SHARD_COUNT": str(getattr(args, "_cos111_shard_count", len(jobs))),
                    "AGENT37_JOB_NAME": job["name"],
                }}
            wrapper = base64.b64encode(REMOTE_WRAPPER.encode()).decode()
            client.python(iid,
                "import tarfile,json,base64\n"
                "from pathlib import Path\n"
                f"root=Path({REMOTE!r})\n"
                "with tarfile.open(root/'control/input.tar.gz') as t:\n"
                " for member in t:\n"
                "  rel=Path(member.name)\n"
                "  if not member.isfile() or rel.is_absolute() or '..' in rel.parts:\n"
                "   raise RuntimeError('Unsafe input archive member')\n"
                "  target=root/'job'/rel\n"
                "  target.parent.mkdir(parents=True,exist_ok=True)\n"
                "  with t.extractfile(member) as src, open(target,'wb') as dst:\n"
                "   dst.write(src.read())\n"
                f"(root/'control/config.json').write_text({json.dumps(config)!r})\n"
                f"(root/'control/wrapper.py').write_bytes(base64.b64decode({wrapper!r}))\n")
            check()
            proc = client.execute(
                iid,
                f"python3 {REMOTE}/control/wrapper.py > {REMOTE}/control/wrapper.log 2>&1",
                background=True)
            while True:
                check()
                poll = client.python(iid,
                    "import json,os\n"
                    f"p={REMOTE + '/control/done.json'!r}\n"
                    "if os.path.exists(p):\n print(open(p).read())\n"
                    "else:\n"
                    " try:\n"
                    f"  os.kill({proc['pid']},0)\n"
                    "  print('{}')\n"
                    " except ProcessLookupError:\n"
                    "  print(json.dumps({'missing':True}))\n")
                done = json.loads(poll["stdout"])
                if done.get("missing"):
                    raise FleetError("Remote job wrapper exited without a completion record.")
                if "exit_code" in done:
                    result.update(exit_code=done["exit_code"], job_seconds=round(done["seconds"], 3))
                    break
                cancel.wait(min(args.poll_interval, max(0.1, deadline - time.monotonic())))

            client.python(iid,
                "import tarfile,os\n"
                "from pathlib import Path\n"
                f"root=Path({REMOTE!r})\n"
                "total=0\n"
                "with tarfile.open(root/'control/results.tar.gz','w:gz') as t:\n"
                " for folder,prefix in [(root/'output','output'),(root/'control','logs')]:\n"
                "  for base,dirs,files in os.walk(folder,followlinks=False):\n"
                "   for name in sorted(files):\n"
                "    p=Path(base)/name\n"
                "    if prefix=='logs' and name not in ('stdout.log','stderr.log','wrapper.log','done.json'):\n"
                "     continue\n"
                "    if p.is_symlink() or not p.is_file():\n"
                "     raise RuntimeError('Unsupported output file: '+str(p))\n"
                "    total += p.stat().st_size\n"
                f"    if total > {MAX_TRANSFER}:\n"
                "     raise RuntimeError('Output exceeds 100 MB')\n"
                "    t.add(p,arcname=str(Path(prefix)/p.relative_to(folder)),recursive=False)\n")
            archive = client.download(iid, f"{REMOTE}/control/results.tar.gz", check_download)
            safe_extract(archive, dest, client._key)
            result["status"] = "succeeded" if result["exit_code"] == 0 else "failed"
        except BaseException as e:
            result["status"] = "failed"
            result["error"] = client.redact(f"{type(e).__name__}: {e}")
            log(f"[{index}] {result['error']}")
        finally:
            try:
                reconcile_shard(client, store, batch, index)
                with store.transaction(save=False) as data:
                    s = dict(data["batches"][batch]["shards"][str(index)])
                if s.get("id"):
                    result["instance_id"] = s["id"]
                result["deleted"] = bool(s.get("deleted"))
                if s.get("attempted") and not s.get("deleted"):
                    result["status"] = "cleanup_failed"
                if s.get("id") and s.get("deleted"):
                    log(f"[{index}] deleted {s['id']} (verified)")
            except BaseException as e:
                result["status"] = "cleanup_failed"
                result["cleanup_error"] = client.redact(e)
            result["runtime_seconds"] = round(time.time() - shard_start, 3)

    previous = {}
    def on_signal(signum, frame):
        cancel.set()
        raise KeyboardInterrupt(f"Received signal {signum}")

    try:
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                previous[sig] = signal.signal(sig, on_signal)
        admit(client, store, batch, jobs, workers, resources, args)
        admitted = True
        # Independent local watchdog handles SIGKILL or a crashed controller.
        subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "_watchdog", batch],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, close_fds=True)
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=workers)
        futures = [pool.submit(worker, i) for i in range(len(jobs))]
        for f in concurrent.futures.as_completed(futures):
            f.result()
    except BaseException as e:
        interrupted = e
        cancel.set()
    finally:
        for sig in previous:
            signal.signal(sig, signal.SIG_IGN)
        try:
            if pool is not None:
                pool.shutdown(wait=True, cancel_futures=True)
            if not admitted:
                with store.transaction(save=False) as data:
                    admitted = batch in data["batches"]
            if admitted:
                cleanup_errors = cleanup_batch(client, store, batch)
        except BaseException as e:
            cleanup_errors.append(client.redact(e))
        finally:
            fcntl.flock(owner, fcntl.LOCK_UN)
            owner.close()
            for sig, handler in previous.items():
                signal.signal(sig, handler)

    with store.transaction(save=False) as data:
        b = data["batches"].get(batch)
        if b:
            for i, r in enumerate(results):
                s = b["shards"][str(i)]
                if s.get("id"):
                    r["instance_id"] = s["id"]
                    r["deleted"] = bool(s.get("deleted"))
                r["estimated_cost_usd"] = round(shard_cost(s), 8)
    summary = {
        "batch_id": batch, "output_dir": str(output),
        "runtime_seconds": round(time.time() - started, 3),
        "success": interrupted is None and not cleanup_errors and all(
            r["status"] == "succeeded" and r.get("deleted") for r in results),
        "jobs": results, "cleanup_errors": cleanup_errors,
    }
    if interrupted is not None:
        summary["error"] = client.redact(f"{type(interrupted).__name__}: {interrupted}")
    atomic_json(output / "summary.json", summary)
    try:
        import sys as _tsys
        from pathlib import Path as _TPath
        _troot = str(_TPath(__file__).resolve().parents[2])
        if _troot not in _tsys.path:
            _tsys.path.append(_troot)
        from research.telemetry.lane_hooks import emit_batch_compute
        emit_batch_compute("agent37", summary)
    except Exception:
        pass
    return summary


def status(client):
    billing = client.billing()
    instances = client.instances()
    store = Store()
    with store.transaction(save=False) as data:
        spent, reserved = totals(data)
    items = []
    for i in instances:
        items.append({k: i.get(k) for k in ("id", "name", "status", "type", "resources", "created")}
                     | {"managed": managed(i)})
    auto = billing.get("auto_top_up") or {}
    return {
        "authenticated": True,
        "active_count": sum(i.get("status") not in INACTIVE for i in instances),
        "total_count": len(instances),
        "instances": items,
        "billing": {
            "balance_usd": billing["balance_usd"], "tier": billing["tier"],
            "memory_limit_gb": billing["memory_limit_gb"],
            "past_due": billing.get("past_due"),
            "auto_top_up_enabled": bool(auto.get("enabled")),
        },
        "guardrails": {
            "ram_limit_gb": min(MAX_RAM_GB, billing["memory_limit_gb"]),
            "hard_cap_usd": HARD_CAP_USD, "default_budget_usd": FUNDED_BUDGET_USD,
            "estimated_spent_usd": round(spent, 8), "reserved_usd": round(reserved, 8),
        },
    }


def cleanup(client, args):
    store = Store()
    actions, skipped, errors = [], [], []
    with store.transaction(save=False) as snapshot:
        instances = client.instances()
        batches = set()
        for bid, b in snapshot["batches"].items():
            if b["status"] != "closed":
                if store.owner_alive(bid):
                    skipped.append({"batch_id": bid, "reason": "active controller"})
                else:
                    batches.add(bid)
        for inst in instances:
            if managed(inst):
                bid = (inst.get("metadata") or {}).get("batch")
                if bid in snapshot["batches"]:
                    if store.owner_alive(bid):
                        continue
                    batches.add(bid)
                else:
                    actions.append({"id": inst["id"], "reason": "untracked managed instance"})
            elif args.include_unmanaged and inst.get("status") in INACTIVE:
                actions.append({"id": inst["id"], "reason": "unmanaged " + inst["status"]})
            else:
                skipped.append({"id": inst["id"], "reason": "unmanaged instance"})

    if args.dry_run:
        return {"dry_run": True, "orphaned_batches": sorted(batches),
                "instances": actions, "skipped": skipped}

    for bid in sorted(batches):
        with open(store.owner_path(bid), "a+") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                skipped.append({"batch_id": bid, "reason": "active controller"})
                continue
            errs = cleanup_batch(client, store, bid, stop=args.stop)
            errors.extend(errs)
            actions.append({"batch_id": bid, "action": "stop" if args.stop else "delete",
                            "success": not errs})
    for action in actions:
        if "id" in action:
            try:
                action["result"] = client.destroy(action["id"], stop=args.stop)
            except Exception as e:
                errors.append(client.redact(e))
    remaining = client.instances()
    return {"actions": actions, "skipped": skipped, "errors": errors,
            "remaining_count": len(remaining),
            "remaining_ids": [i["id"] for i in remaining]}


def watchdog(client, batch):
    store = Store()
    while True:
        with store.transaction(save=False) as data:
            b = data["batches"].get(batch)
            if b is None or b["status"] == "closed":
                return
            now = time.time()
            expired = [s for s in b["shards"].values()
                       if s.get("attempted") and not s.get("deleted")
                       and s.get("deadline") and now > s["deadline"]]
        alive = store.owner_alive(batch)
        if not alive or expired:
            if alive and expired:
                pid = b.get("pid")
                try:
                    cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
                    if b"agent37_runner.py" in cmdline and b"run-batch" in cmdline:
                        os.kill(pid, signal.SIGTERM)
                except (OSError, TypeError):
                    pass
                time.sleep(15)
            with open(store.owner_path(batch), "a+") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                except BlockingIOError:
                    locked = False
                if locked or expired:
                    errs = cleanup_batch(client, store, batch)
                    if not errs:
                        return
        time.sleep(3)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Verify API authentication and list instances.")
    r = sub.add_parser("run-batch", help="Run Python jobs in parallel ephemeral sandboxes.")
    r.add_argument("--script", help="Python script to run on every shard.")
    r.add_argument("--manifest", help="JSON manifest containing distinct jobs.")
    r.add_argument("--parallel", type=int, default=None, help="Maximum simultaneous sandboxes, up to 50. Defaults to 50 for --manifest and 1 for --script.")
    r.add_argument("--input", action="append", default=[], help="File or directory to upload; repeatable.")
    r.add_argument("--pip", action="append", default=[], help="PyPI package to install; repeatable.")
    r.add_argument("--memory", type=int, choices=sorted(SHAPES), default=4, help="RAM in GB (default: 4).")
    r.add_argument("--disk", type=int, help="Disk in GB.")
    r.add_argument("--type", choices=sorted(MULTIPLIERS), default="default")
    r.add_argument("--timeout", type=int, default=3600, help="Seconds allowed per shard, including setup (default: 3600; maximum: 7 days).")
    r.add_argument("--poll-interval", type=finite_positive, default=2.0)
    r.add_argument("--max-cost", type=finite_positive, default=None, help="Optional per-batch cost limit in USD. By default only the total budget and wallet balance apply.")
    r.add_argument("--total-budget", type=finite_positive, default=FUNDED_BUDGET_USD,
                   help="Cumulative fleet budget; default $56, never above $75.")
    r.add_argument("--output-dir", help="New directory for downloaded results.")
    r.add_argument("--dry-run", action="store_true", help="Validate inputs and guardrails without creating sandboxes.")
    r.add_argument("args", nargs=argparse.REMAINDER, help="Arguments passed to the script after --.")
    c = sub.add_parser("cleanup", help="Delete orphaned, idle, or finished fleet sandboxes.")
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--stop", action="store_true", help="Stop instead of delete; stopped disks still incur charges.")
    c.add_argument("--include-unmanaged", action="store_true",
                   help="Also clean unmanaged sleeping, stopped, or failed instances.")
    w = sub.add_parser("_watchdog")
    w.add_argument("batch")
    return p


def main():
    args = parser().parse_args()
    client = None
    try:
        client = Client()
        if args.command == "status":
            result = status(client)
        elif args.command == "run-batch":
            result = run_batch(client, args)
        elif args.command == "cleanup":
            result = cleanup(client, args)
        else:
            watchdog(client, args.batch)
            return 0
        print(client.redact(json.dumps(result, indent=2)))
        if result.get("success") is False or result.get("errors"):
            return 1
        return 0
    except Exception as e:
        message = str(e)
        print("Error: " + (client.redact(message) if client else message), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
