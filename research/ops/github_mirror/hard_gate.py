#!/usr/bin/env python3
"""Hard exclusions and final pre-push secret gate for the sanitized GitHub mirror."""
import argparse, fnmatch, hashlib, json, os, re, shutil, subprocess, sys, tarfile, tempfile, urllib.request
from datetime import datetime
from pathlib import Path

VERSION = "8.21.2"
ARCHIVE_SHA256 = "5bc41815076e6ed6ef8fbecc9d9b75bcae31f39029ceb55da08086315316e3ba"

def log(msg):
    line = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    run = os.environ.get("RUN_ID")
    line += (f" [{run}] " if run else " ") + msg
    print(line, file=sys.stderr if len(sys.argv)>1 and sys.argv[1]=="ensure" else sys.stdout, flush=True)
    sync = os.environ.get("SYNC_LOG")
    if sync:
        with open(sync, "a") as f:
            f.write(line + "\n")

def safe(value, root=None):
    s = str(value or "")
    if root:
        try:
            p = Path(s)
            if p.is_absolute():
                s = str(p.relative_to(root))
        except ValueError:
            pass
    # Escape control characters so filenames cannot create additional log lines.
    return json.dumps(s, ensure_ascii=True)[1:-1]

def forbidden(path):
    p = path.replace("\\", "/").strip("/")
    low = p.lower()
    parts = low.split("/")
    n = parts[-1]
    padded = "/" + low + "/"
    dirs = set(parts[:-1])

    if n.startswith(".env") or n.endswith((".pem", ".key")):
        return "environment-or-key-file"
    if re.match(r"^id_(rsa|dsa|ecdsa|ed25519|xmss|mldsa)", n):
        return "ssh-key"
    if (".ssh" in parts or "runpod_gpu_keys" in parts or ".runpod_ssh_backup" in parts
            or n.startswith("id_runpod") or re.match(r"^runpod.*(?:ssh|key).*$", n) and not n.endswith((".py", ".md", ".sh"))):
        return "ssh-key"
    if re.search(r"(^|[_.-])(private|priv)[_-]?key([_.-]|$)", n) or n in ("privatekey", "privatekey.txt", "privatekey.json"):
        return "private-key-file"
    if "kalshi" in low:
        if re.search(r"kalshi.*(credential|private|secret)|((credential|private|secret).*kalshi)", n):
            return "kalshi-credentials"
        if re.fullmatch(r"kalshi(?:[_-](?:readonly|api|access|auth))*[_-]key(?:[_-]id)?(?:\.[a-z0-9]+)?", n):
            return "kalshi-credentials"
        if any(d in (".kalshi", "kalshi_credentials", "kalshi_keys") for d in dirs):
            return "kalshi-credentials"
    if ".tar.zst" in n:
        return "offload-archive"
    for segment in ("/research/backup_bot/manifests/", "/backups/run/", "/data/ops/drive_offload_queue/"):
        if segment in padded:
            return "offload-artifact"
    if re.search(r"(^|[_\-.])(offload|drive|cold)([_\-.]|$)", n) and "manifest" in n:
        return "offload-manifest"
    if n.endswith(".tar.zst.parts.sha256"):
        return "offload-manifest"

    # Preserve existing hard exclusions.
    if n in ("master.db", "snapshots.db", "pm.db", "game_model.py", "picks.py") or n.endswith((".db", ".db-wal", ".db-shm")):
        return "existing-protected-file"
    if ("master.db" in n or "snapshots.db" in n) and (".zst" in n or ".gz" in n or ".zip" in n):
        return "existing-protected-file"
    return None

def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])

def entries(raw):
    return [x for x in raw.split(b"\0") if x]

def content_reason(path, data_prefix):
    n = os.path.basename(path).lower()
    if n.startswith("id_"):
        if re.search(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----", data_prefix):
            return "ssh-key"
    return None

def clean(repo):
    count = 0
    def error(e):
        raise e
    for dp, dns, fns in os.walk(repo, topdown=True, followlinks=False, onerror=error):
        dns[:] = [d for d in dns if not (Path(dp) == repo and d == ".git")]
        # A forbidden directory itself may be a symlink.
        for name in list(dns) + fns:
            p = Path(dp) / name
            rel = p.relative_to(repo).as_posix()
            is_dir = p.is_dir() and not p.is_symlink()
            reason = forbidden(rel)
            if is_dir:
                if reason == "offload-artifact" or name.lower() in (".ssh", "runpod_gpu_keys", ".runpod_ssh_backup"):
                    shutil.rmtree(p)
                    dns.remove(name)
                else:
                    continue
            else:
                if not reason and name.lower().startswith("id_") and not p.is_symlink() and p.is_file():
                    with p.open("rb") as f:
                        reason = content_reason(rel, f.read(65536))
                if not reason:
                    continue
                p.unlink()
                if name in dns:
                    dns.remove(name)
            count += 1
            log(f"hard exclusion: rule={reason} path={safe(rel)}")
    log(f"hard exclusions: removed {count} mirror entries")

def blob_prefix(repo, oid):
    p = subprocess.Popen(["git", "-C", str(repo), "cat-file", "blob", oid], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        return p.stdout.read(65536)
    finally:
        p.stdout.close()
        if p.poll() is None:
            p.terminate()
        p.wait()

def check_objects(repo, objects, context):
    bad = set()
    for path, mode, oid in objects:
        reason = forbidden(path)
        if not reason and os.path.basename(path).lower().startswith("id_") and mode != "160000":
            reason = content_reason(path, blob_prefix(repo, oid))
        if reason:
            bad.add((reason, path))
    for reason, path in sorted(bad):
        log(f"gitleaks gate abort: rule=hard-exclusion/{reason} path={safe(path)} context={context}")
    if bad:
        raise RuntimeError(f"{len(bad)} forbidden files in {context}")

def index_entries(repo):
    out = []
    for raw in entries(git(repo, "ls-files", "--stage", "-z")):
        meta, path = raw.split(b"\t", 1)
        mode, oid, stage = meta.decode().split()
        if stage != "0":
            raise RuntimeError("unmerged index")
        out.append((os.fsdecode(path), mode, oid))
    return out

def tree_entries(repo, commit):
    out = []
    for raw in entries(git(repo, "ls-tree", "-r", "-z", commit)):
        meta, path = raw.split(b"\t", 1)
        mode, _, oid = meta.decode().split()
        out.append((os.fsdecode(path), mode, oid))
    return out

def executable(p):
    return bool(p and os.path.isfile(p) and os.access(p, os.X_OK))

def find_gitleaks(preferred):
    candidates = [preferred, str(Path.home()/".local/bin/gitleaks"), "/usr/local/bin/gitleaks", shutil.which("gitleaks")]
    for p in candidates:
        if executable(p):
            return p
    return None

def ensure(preferred):
    found = find_gitleaks(preferred)
    if found:
        return found
    import platform
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
        raise RuntimeError("cannot install gitleaks on unsupported platform")
    name = f"gitleaks_{VERSION}_linux_x64.tar.gz"
    base = f"https://github.com/gitleaks/gitleaks/releases/download/v{VERSION}/"
    dest = Path.home()/".local/bin/gitleaks"
    dest.parent.mkdir(parents=True, exist_ok=True)
    log(f"gitleaks missing; installing official release {VERSION}")
    with tempfile.TemporaryDirectory(prefix="gitleaks-install-", dir="/var/tmp") as td:
        with urllib.request.urlopen(base + name, timeout=60) as r:
            data = r.read()
        with urllib.request.urlopen(base + f"gitleaks_{VERSION}_checksums.txt", timeout=60) as r:
            checksums = r.read().decode()
        expected = [line.split()[0] for line in checksums.splitlines()
                    if len(line.split()) == 2 and line.split()[1].lstrip("*") == name]
        actual = hashlib.sha256(data).hexdigest()
        if expected != [actual] or actual != ARCHIVE_SHA256:
            raise RuntimeError("gitleaks checksum verification failed")
        archive = Path(td)/name
        archive.write_bytes(data)
        with tarfile.open(archive, "r:gz") as tf:
            member = tf.getmember("gitleaks")
            if not member.isfile():
                raise RuntimeError("invalid gitleaks archive")
            binary = tf.extractfile(member).read()
        fd, tmp = tempfile.mkstemp(prefix=".gitleaks-", dir=dest.parent)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(binary)
            os.chmod(tmp, 0o755)
            os.replace(tmp, dest)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    log(f"gitleaks installed: version={VERSION} checksum=verified path={dest}")
    return str(dest)

def run_scan(gitleaks, version, cfg, args, label, root, tmp):
    report = Path(tmp)/f"{label}.json"
    ignore = Path(tmp)/"empty-ignore"
    ignore.mkdir(exist_ok=True)
    if report.exists():
        report.unlink()
    env = dict(os.environ, GOMEMLIMIT="512MiB", GOMAXPROCS="2", TMPDIR="/var/tmp")
    env.pop("GITLEAKS_CONFIG", None)
    env.pop("GITLEAKS_CONFIG_TOML", None)
    cmd = ["nice", "-n", "10", "ionice", "-c2", "-n7", gitleaks, *args,
           "--no-banner", "--no-color", "--redact=100", "--ignore-gitleaks-allow",
           "--gitleaks-ignore-path", str(ignore), "-c", str(cfg),
           "--exit-code", "10", "--report-format", "json", "--report-path", str(report)]
    rc = "unavailable"
    findings = None
    scanner_error = False
    try:
        p = subprocess.run(cmd, cwd=tmp, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        rc = p.returncode
        output = p.stdout + b"\n" + p.stderr
        scanner_error = bool(re.search(rb"(?:^|\s)(?:ERR|FTL|ERROR|FATAL)(?:\s|$)", output))
        data = json.loads(report.read_text())
        if isinstance(data, list) and all(isinstance(x, dict) for x in data):
            findings = data
    except Exception:
        scanner_error = True
    ok = rc == 0 and findings == [] and not scanner_error
    log(f"gitleaks scope={label} version={version} exit_code={rc} findings={len(findings) if findings is not None else 'unknown'} result={'pass' if ok else 'abort'}")
    if findings:
        pairs = sorted(set((safe(x.get("RuleID", "unknown")), safe(x.get("File", "unknown"), root)) for x in findings))
        for rule, path in pairs:
            log(f"gitleaks finding: rule={rule} path={path}")
    if not ok:
        raise RuntimeError(f"gitleaks {label} did not pass")

def get_remote(repo):
    out = git_timeout(repo, "ls-remote", "--exit-code", "origin", "refs/heads/main")
    lines = out.decode().splitlines()
    if len(lines) != 1:
        raise RuntimeError("cannot determine remote main")
    sha, ref = lines[0].split("\t")
    if ref != "refs/heads/main" or not re.fullmatch(r"[0-9a-f]{40,64}", sha):
        raise RuntimeError("invalid remote main")
    return sha

def git_timeout(repo, *args):
    return subprocess.check_output(["git","-C",str(repo),*args],timeout=60)

def assert_exact(repo, head):
    if git(repo,"rev-parse","HEAD").decode().strip() != head:
        raise RuntimeError("HEAD changed during pre-push scan")
    # Compare tracked working files and index against the commit being pushed.
    for args in (("diff","--quiet","--no-ext-diff",head,"--"),
                 ("diff","--cached","--quiet","--no-ext-diff",head,"--")):
        p=subprocess.run(["git","-C",str(repo),*args],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if p.returncode != 0:
            raise RuntimeError("working tree or index differs from commit to be pushed")
    untracked=entries(git(repo,"ls-files","--others","--exclude-standard","-z"))
    if untracked:
        raise RuntimeError("untracked files in mirror before push")

LFS_RE = re.compile(rb"version https://git-lfs.github.com/spec/v1\r?\noid sha256:([0-9a-f]{64})\r?\nsize ([0-9]+)")

def lfs_objects(repo, commits):
    result = []
    seen = set()
    # Look only at paths marked for LFS, plus inspect small blobs for LFS pointers.
    proc = subprocess.Popen(["git","-C",str(repo),"cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    checked = set()
    try:
        for c in commits:
            for path, mode, oid in tree_entries(repo,c):
                if (oid,path) in checked:
                    continue
                checked.add((oid,path))
                if mode == "160000":
                    raise RuntimeError("submodule in commit to be pushed")
                if not (path.startswith("db_snapshots/") or ".zst" in path.lower()):
                    continue
                proc.stdin.write((oid+"\n").encode()); proc.stdin.flush()
                header=proc.stdout.readline().decode().split()
                if len(header)!=3 or header[1]!="blob":
                    raise RuntimeError("cannot read git blob")
                size=int(header[2])
                data=proc.stdout.read(size); proc.stdout.read(1)
                m=LFS_RE.match(data)
                if m:
                    loid=m.group(1).decode()
                    if (loid,path) not in seen:
                        seen.add((loid,path)); result.append((path,loid,int(m.group(2))))
    finally:
        proc.stdin.close()
        proc.wait()
    return result

def gate(repo, gitleaks, cfg):
    head=git(repo,"rev-parse","HEAD").decode().strip()
    remote=get_remote(repo)
    git(repo,"cat-file","-e",remote+"^{commit}")
    ancestor=subprocess.run(["git","-C",str(repo),"merge-base","--is-ancestor",remote,head])
    if ancestor.returncode:
        raise RuntimeError("remote main is not an ancestor of the commit to be pushed")
    commits=git(repo,"rev-list","--reverse",remote+".."+head).decode().split()
    check_objects(repo,index_entries(repo),"index")
    check_objects(repo,tree_entries(repo,head),"HEAD")
    for c in commits:
        check_objects(repo,tree_entries(repo,c),"outgoing-commit")
    assert_exact(repo,head)

    version=subprocess.check_output([gitleaks,"version"],text=True).strip()
    if not re.fullmatch(r"[A-Za-z0-9.+_-]+",version):
        raise RuntimeError("invalid gitleaks version")
    log(f"pre-push gitleaks gate: version={version} local_sha={head} remote_sha={remote} outgoing_commits={len(commits)}")
    with tempfile.TemporaryDirectory(prefix="mirror-gate-",dir="/var/tmp") as tmp:
        frozen=Path(tmp)/"config.toml"
        shutil.copyfile(cfg,frozen)
        run_scan(gitleaks,version,frozen,["detect","--no-git","--source",str(repo)],"working-tree",repo,tmp)
        if commits:
            run_scan(gitleaks,version,frozen,["git",f"--log-opts=--root -m --full-history {remote}..{head}",str(repo)],"outgoing-commits",repo,tmp)
        else:
            log(f"gitleaks scope=outgoing-commits version={version} exit_code=skipped findings=0 result=pass")

        # LFS uploads the actual objects, whereas git history contains pointers.
        objects=lfs_objects(repo,commits)
        if objects:
            current={p:oid for p,_,oid in tree_entries(repo,head)}
            extra=[]
            for path,loid,size in objects:
                work=repo/path
                matched=False
                if work.is_file() and not work.is_symlink() and work.stat().st_size==size:
                    h=hashlib.sha256()
                    with work.open("rb") as f:
                        for b in iter(lambda:f.read(1024*1024),b""):
                            h.update(b)
                    matched=h.hexdigest()==loid
                if not matched:
                    extra.append((path,loid,size))
            if extra:
                localenv=git(repo,"lfs","env").decode().splitlines()
                media=next((line.split("=",1)[1] for line in localenv if line.startswith("LocalMediaDir=")),None)
                if not media:
                    raise RuntimeError("cannot locate LFS media")
                scanroot=Path(tmp)/"lfs"
                scanroot.mkdir()
                mapping={}
                for i,(path,loid,size) in enumerate(extra):
                    src=Path(media)/loid[:2]/loid[2:4]/loid
                    if not src.is_file() or src.stat().st_size!=size:
                        raise RuntimeError("outgoing LFS object unavailable for scanning")
                    d=scanroot/str(i)
                    d.mkdir()
                    dst=d/Path(path).name
                    shutil.copyfile(src,dst)
                    mapping[str(i)]=path
                try:
                    run_scan(gitleaks,version,frozen,["detect","--no-git","--source",str(scanroot)],"outgoing-lfs",scanroot,tmp)
                except RuntimeError:
                    for i,path in mapping.items():
                        log(f"outgoing LFS scan included path={safe(path)} scan_directory={i}")
                    raise
    assert_exact(repo,head)
    if get_remote(repo)!=remote:
        raise RuntimeError("remote main changed during pre-push scan")
    log(f"pre-push gitleaks gate: result=pass local_sha={head}")

def main():
    os.umask(0o077)
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=["ensure","clean","index","gate"])
    ap.add_argument("--repo",required=True)
    ap.add_argument("--gitleaks",default="")
    ap.add_argument("--config",default="")
    a=ap.parse_args()
    repo=Path(a.repo).resolve()
    try:
        if a.action=="ensure":
            print(ensure(a.gitleaks))
        elif a.action=="clean":
            clean(repo)
        elif a.action=="index":
            check_objects(repo,index_entries(repo),"index")
            log("hard exclusion check: result=pass context=index")
        elif a.action=="gate":
            gate(repo,a.gitleaks,a.config)
    except Exception as e:
        # Avoid emitting subprocess output or exception details containing file contents.
        detail=str(e) if isinstance(e,RuntimeError) else type(e).__name__
        log(f"sanitization gate: action={a.action} result=abort reason={detail}")
        return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
