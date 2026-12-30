#!/usr/bin/env python3
"""Local zero-Grok-Bot scheduler for master-betting (replaces heavy recurring Grok Bot routines).

Tier A (pure Python/bash, 0 Grok Bot + 0 OpenCode): game_lines_capture, offfeed_keepalive, box_health_check,
  data_freshness_check, risk_bankroll_audit, compliance_audit.
Tier F (github_code_scout, daily 1:30 PM PT, OpenCode $0 free models only, 0% Go Plus).
Tier B (budget-capped OpenCode Go Plus, gated on rolling 5h usage < 65%): idea_tree_growth, bug_hunt,
  broad_discovery_research (self-directed Reddit/arXiv/SSRN/Kaggle/GitHub/HN/blog scout; maintains research/discovery/
  sources.json, queues 2-3 DISC-NNN experiments; Reddit .json gave 403 / .rss 429 from the box on Dec 16 2026).
box_health_check calls ONE claude-haiku-5-5 diagnosis only on a real failure with rolling 5h < 70% (max 1 per 6h).

Single instance: fcntl.flock logs/opencode_cron.lock; PID logs/opencode_cron.pid; state logs/opencode_cron_state.json;
log logs/opencode_cron.log; alerts logs/opencode_cron_alerts.jsonl. Times are America/Los_Angeles.
Hard limits: never writes master.db / odds_hist.db / pm.db / snapshots.db / WAL, never touches recorder,
kalshi_refresh_loop.sh, stall_watchdog, :8787, forever2.sh, live models, fb_* Freebuff sessions; no pushes;
local git commit --only of its own output files. OPENCODE_API_KEY is only read from the environment.

Usage: opencode_cron.py              run forever
       opencode_cron.py --once --job NAME   run one job now and exit (exit code = job result)
       opencode_cron.py --list
"""
import argparse, fcntl, glob, json, os, re, shutil, signal, subprocess, sys, threading, time, traceback
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

BASE = "/workspace/master-betting/research/freebuff_runs"
REPO = "/workspace/master-betting"
LOGS = os.path.join(BASE, "logs")
sys.path.insert(0, BASE)
import opencode_usage  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")
STATE = os.path.join(LOGS, "opencode_cron_state.json")
LOG = os.path.join(LOGS, "opencode_cron.log")
ALERTS = os.path.join(LOGS, "opencode_cron_alerts.jsonl")
OPENCODE = os.path.expanduser("~/.opencode/bin/opencode")
LIGHT_MODEL = "opencode-go/claude-haiku-5-5"
FALLBACK_MODEL = "opencode-go/gpt-6-luna"
PROTECTED = ["master.db", "odds_hist.db", "pm.db", "snapshots.db"]
os.makedirs(LOGS, exist_ok=True)
_lock = threading.Lock()


def now_pt():
    return datetime.now(PT)


def ts():
    return now_pt().strftime("%Y-%m-%d %H:%M:%S %Z")


def log(*a):
    with _lock, open(LOG, "a") as f:
        print(ts(), *a, file=f, flush=True)


def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {"jobs": {}}


def save_state(st):
    tmp = STATE + ".tmp.%d" % os.getpid()
    json.dump(st, open(tmp, "w"), indent=1, default=str)
    os.replace(tmp, STATE)


def update_job_state(name, **kw):
    with _lock:
        st = load_state()
        st.setdefault("jobs", {}).setdefault(name, {}).update(kw)
        save_state(st)
        return st["jobs"][name]


def alert(job, msg, **kw):
    row = dict(pt=ts(), job=job, msg=msg, **kw)
    with _lock, open(ALERTS, "a") as f:
        f.write(json.dumps(row, default=str) + "\n")
    log("ALERT", job, msg)


def append_jsonl(path, row):
    path = path if os.path.isabs(path) else os.path.join(REPO, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(row, default=str) + "\n")


def sh(cmd, timeout=600, cwd=REPO):
    try:
        p = subprocess.run(cmd, shell=isinstance(cmd, str), cwd=cwd, capture_output=True, text=True, timeout=timeout,
                           stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout[-4000:], p.stderr[-4000:]
    except subprocess.TimeoutExpired:
        return 124, "", "timeout after %ss" % timeout


def procs():
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            argv = open("/proc/%s/cmdline" % d, "rb").read().decode(errors="replace").replace("\0", " ").strip()
            stat = open("/proc/%s/stat" % d).read().split(")")[-1].split()
            out.append((int(d), stat[0], argv))
        except Exception:
            continue
    return out


def git_commit_only(paths, msg):
    paths = [p for p in paths if os.path.exists(os.path.join(REPO, p))]
    big = [p for p in paths if os.path.getsize(os.path.join(REPO, p)) > 5 * 1024 * 1024]
    paths = [p for p in paths if p not in big]
    if not paths:
        return None
    sh(["git", "add", "--"] + paths, timeout=120)
    rc, out, err = sh(["git", "commit", "--only", "-m", msg, "--"] + paths, timeout=180)
    if rc != 0:
        if "nothing to commit" not in (out + err) and "no changes added" not in (out + err):
            log("commit failed", rc, (out + err)[-300:])
        return None
    rc, out, _ = sh(["git", "rev-parse", "--short", "HEAD"], timeout=30)
    return out.strip()


# ---------------------------------------------------------------- OpenCode (Tier B) helper
PERSONALITY_BY_JOB = {
    "box_health_check": (
        "PERSONALITY: The Mechanic — fix-it-now problem solver; finds root causes and verifies fixes.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
        "\n"
    ),
    "idea_tree_growth": (
        "PERSONALITY: The Inventor — bold and creative; turns hunches into testable edges.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
        "\n"
    ),
    "bug_hunt": (
        "PERSONALITY: The Mechanic — fix-it-now problem solver; finds root causes and verifies fixes.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
        "\n"
    ),
    "broad_discovery_research": (
        "PERSONALITY: The Hunter — curious, hungry, always stalking the next real edge.\n"
        "MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\n"
        "No \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n"
        "\n"
    ),
}

def run_opencode_light(job, prompt, timeout=900, max_rolling=65.0, model=LIGHT_MODEL):
    """Run one budget-capped OpenCode session. Returns (ran, rc, info)."""
    if not os.environ.get("OPENCODE_API_KEY"):
        return False, None, {"skip": "no OPENCODE_API_KEY in env"}
    u = opencode_usage.get_usage(max_age=30, force=True)
    rp = u.get("rolling_pct")
    if rp is None or rp >= max_rolling or u.get("limit_seen_30m") or (u.get("weekly_pct") or 0) >= opencode_usage.WEEK_HOLD:
        return False, None, {"skip": "budget gate", "rolling_pct": rp, "weekly_pct": u.get("weekly_pct"),
                             "limit": u.get("limit_seen_30m")}
    safety = ("HARD RULES: Lightweight scheduled job '%s'. Be brief: at most ~15 tool calls. Treat every *.db / WAL as "
              "read-only (sqlite only via file:<path>?mode=ro); never touch master.db, odds_hist.db, pm.db, snapshots.db, "
              "recorders, scripts/kalshi_refresh_loop.sh, stall_watchdog, port 8787, forever2.sh, live models, fb_* tmux "
              "sessions or other agents' processes. No bets, no trading APIs, no git commit/push, never read/print/write "
              "secrets or environment variables. Do not ask questions.\n\n" % job)
    lp = os.path.join(LOGS, "cron_%s.oc.log" % job)
    personality = PERSONALITY_BY_JOB.get(job, "PERSONALITY: The Workforce/Scientist — tireless, rigorous, ships tested edges.\nMINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.\nNo \"nobody can\" talk; report measured progress toward the target plainly. All existing hard rules still apply.\n\n")
    cmd = [OPENCODE, "run", "--auto", "--format", "json", "-m", model, "--title", "cron-" + job, "--dir", REPO, safety + personality + prompt]
    env = dict(os.environ)
    env["PATH"] = os.path.expanduser("~/.opencode/bin") + ":" + env.get("PATH", "")
    t0 = time.time()
    with open(lp, "a") as lf:
        lf.write("\n===== %s start model=%s\n" % (ts(), model)); lf.flush()
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=REPO, env=env,
                             start_new_session=True)
        rc, stopped = None, None
        while True:
            try:
                rc = p.wait(timeout=60)
                break
            except subprocess.TimeoutExpired:
                pass
            hs, uu = opencode_usage.hard_stop()
            if time.time() - t0 > timeout or hs or (uu.get("rolling_pct") or 0) >= 80:
                stopped = "timeout" if time.time() - t0 > timeout else "budget rolling=%s%%" % uu.get("rolling_pct")
                try:
                    os.killpg(p.pid, signal.SIGTERM); p.wait(20)
                except Exception:
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except Exception:
                        pass
                break
    u2 = opencode_usage.get_usage(max_age=0, force=True)
    return True, rc, {"model": model, "stopped": stopped, "elapsed_s": int(time.time() - t0),
                      "rolling_before": rp, "rolling_after": u2.get("rolling_pct"), "log": os.path.relpath(lp, REPO)}


# ---------------------------------------------------------------- Tier A jobs
GAME_LINES_LOCK = os.path.join(REPO, "data", "game_lines.db.capture.lock")
GAME_LINES_LOCK_MSG = "another game-lines capture is running"


def _flock_holder_pids(path):
    """PIDs holding a FLOCK on path, from /proc/locks (the lock file itself is empty)."""
    try:
        st = os.stat(path)
    except OSError:
        return []
    dev_ino = "%02x:%02x:%d" % (os.major(st.st_dev), os.minor(st.st_dev), st.st_ino)
    pids = []
    try:
        with open("/proc/locks") as f:
            for line in f:
                parts = line.split()
                # e.g. "30: FLOCK  ADVISORY  WRITE 3112787 fe:10:1573138 0 EOF"
                if len(parts) >= 6 and parts[1] == "FLOCK" and parts[5] == dev_ino and parts[4].isdigit():
                    pids.append(int(parts[4]))
    except OSError:
        pass
    return pids


def _game_lines_loop_lock_holder(lock_path=None):
    """PID of a live 'capture_game_lines.py ... --loop' daemon holding the default capture lock, else None."""
    for pid in _flock_holder_pids(lock_path or GAME_LINES_LOCK):
        try:
            argv = open("/proc/%d/cmdline" % pid, "rb").read().decode(errors="replace").replace(chr(0), " ").split()
        except OSError:
            continue
        if any(a.endswith("capture_game_lines.py") for a in argv) and "--loop" in argv:
            # a daemon pointed at another --db holds a different lock; require the default db (or none given)
            if "--db" in argv:
                db = argv[argv.index("--db") + 1] if argv.index("--db") + 1 < len(argv) else ""
                if os.path.abspath(os.path.join(REPO, db)) != os.path.join(REPO, "data", "game_lines.db"):
                    continue
            return pid
    return None


def job_game_lines_capture():
    rc, out, err = sh("python3 scripts/capture_game_lines.py", timeout=1800)
    # Bugs CoS-048 (Dec 23 2026): capture_game_lines.py exits 2 (argparse p.error) when the capture lock is
    # held by the live --loop daemon, which already captures every 300 s. That is a clean skip, not a failure.
    if rc == 2 and GAME_LINES_LOCK_MSG in (err or "") + (out or ""):
        holder = _game_lines_loop_lock_holder()
        if holder is not None:
            return 0, {"rc": 0, "skipped": "skipped-lock-held", "capture_rc": rc, "lock_holder_pid": holder,
                       "tail": (out + err)[-400:]}
    return rc, {"rc": rc, "tail": (out + err)[-400:]}


def _offfeed_alive():
    pidf = os.path.join(REPO, "research/offfeed_edges/offfeed_loop.pid")
    try:
        pid = int(open(pidf).read().strip())
        argv = open("/proc/%d/cmdline" % pid, "rb").read().decode(errors="replace")
        return ("offfeed_loop.sh" in argv), pid
    except Exception:
        return False, None


def job_offfeed_keepalive():
    alive, pid = _offfeed_alive()
    if alive:
        return 0, {"alive": True, "pid": pid}
    subprocess.Popen("cd /workspace/master-betting/research/offfeed_edges && setsid nohup ./offfeed_loop.sh >/dev/null 2>&1 < /dev/null &",
                     shell=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(8)
    alive2, pid2 = _offfeed_alive()
    log("offfeed_keepalive restart: was pid", pid, "-> alive", alive2, "pid", pid2)
    return (0 if alive2 else 1), {"alive": alive2, "restarted": True, "old_pid": pid, "new_pid": pid2}


KEY_PROCS = {"nonstop_daemon.py": "nonstop_daemon.py", "opencode_daemon.py": "opencode_daemon.py",
             "offfeed_loop.sh": "offfeed_loop.sh", "model_continuous/supervisor.sh": "model_continuous/supervisor.sh"}
ERR_LOGS = ["research/freebuff_runs/logs/opencode_daemon.log", "research/offfeed_edges/logs/loop.out",
            "research/freebuff_runs/logs/opencode_cron.log"]


def job_box_health_check():
    ps = procs()
    status = {}
    for name, pat in KEY_PROCS.items():
        pids = [p for p, s, a in ps if pat in a and s != "Z" and "grep" not in a]
        status[name] = pids[:3]
    missing = [n for n, v in status.items() if not v]
    zombies = sum(1 for _, s, _ in ps if s == "Z")
    try:
        la = os.getloadavg()
    except Exception:
        la = None
    mem = {}
    try:
        for line in open("/proc/meminfo"):
            k, v = line.split(":")
            if k in ("MemTotal", "MemAvailable"):
                mem[k] = int(v.split()[0]) // 1024
    except Exception:
        pass
    du = shutil.disk_usage("/workspace")
    errs = {}
    for lp in ERR_LOGS:
        p = os.path.join(REPO, lp)
        try:
            if time.time() - os.path.getmtime(p) > 6 * 3600:
                continue
            with open(p, "rb") as f:
                f.seek(max(0, os.path.getsize(p) - 40000))
                tail = f.read().decode(errors="replace").splitlines()[-200:]
            n = sum(1 for l in tail if re.search(r"Traceback|ERROR|FAILED", l))
            if n:
                errs[lp] = n
        except Exception:
            continue
    u = opencode_usage.get_usage(max_age=120)
    usage = {k: u.get(k) for k in ("rolling_pct", "weekly_pct", "monthly_pct", "rolling_resets")}
    disk_free_gb = round(du.free / 1e9, 2)
    failures = list(missing)
    if disk_free_gb < 1.0:
        failures.append("disk_free<1GB")
    if mem.get("MemAvailable", 9999) < 300:
        failures.append("mem_available<300MB")
    row = dict(pt=ts(), ok=not failures, failures=failures, procs=status, zombies=zombies, loadavg=la, mem_mb=mem,
               disk_free_gb=disk_free_gb, error_tails=errs, opencode_usage=usage, llm_calls=0)
    if failures:
        st = load_state().get("jobs", {}).get("box_health_check", {})
        last_diag = st.get("last_diag_ts", 0)
        if (usage.get("rolling_pct") or 100) < 70 and time.time() - last_diag > 6 * 3600:
            update_job_state("box_health_check", last_diag_ts=time.time())
            out = "research/issues/diagnosis_%s.md" % now_pt().strftime("%Y%m%d_%H%M")
            ran, rc, info = run_opencode_light("box_health_check", (
                "The local box health check found these failures: %s. Process status: %s. Error counts in log tails: %s. "
                "Diagnose read-only (ps, tail of logs) the most likely cause and write a <=40-line markdown diagnosis with "
                "the exact safe restart command (if any) to %s. Do NOT restart anything yourself." %
                (failures, json.dumps(status), json.dumps(errs), out)), timeout=420, max_rolling=70.0)
            row.update(llm_calls=1 if ran else 0, diagnosis=out if ran else None, diag_info=info)
        alert("box_health_check", "failures: %s" % failures, row=row)
    append_jsonl("research/issues/box_health_local.jsonl", row)
    return 0, {"ok": row["ok"], "failures": failures, "llm_calls": row["llm_calls"], "rolling_pct": usage.get("rolling_pct")}


FRESH_TARGETS = [  # (label, glob relative to repo, max age hours)
    ("game_lines.db", "data/game_lines.db", 30),
    ("game_lines_capture_raw", "data/raw/game_lines_capture/*", 30),
    ("offfeed_loop.out", "research/offfeed_edges/logs/loop.out", 1),
    ("live_game_capture", "research/live_game/capture/*", 6),
    ("real_kalshi_combos.jsonl", "data/real_kalshi_combos.jsonl", 48),
    ("espn_scoreboards", "research/data_guardian/espn_scoreboards/*", 48),
]


def job_data_freshness_check():
    rows = []
    stale = []
    for label, pat, max_h in FRESH_TARGETS:
        files = glob.glob(os.path.join(REPO, pat))
        if not files:
            rows.append({"target": label, "found": False}); stale.append(label + ":missing"); continue
        newest = max(files, key=lambda f: os.path.getmtime(f))
        age_h = round((time.time() - os.path.getmtime(newest)) / 3600, 2)
        ok = age_h <= max_h
        rows.append({"target": label, "newest": os.path.relpath(newest, REPO), "age_h": age_h, "max_h": max_h, "ok": ok})
        if not ok:
            stale.append("%s:%sh" % (label, age_h))
    fp_rc, fp_out, fp_err = None, "", ""
    fp = os.path.join(REPO, "research/data_guardian/freshness_pass.py")
    if os.path.exists(fp):  # existing read-only Data Guardian auditor (opens DBs ?mode=ro)
        fp_rc, fp_out, fp_err = sh("timeout 900 nice -n 10 python3 research/data_guardian/freshness_pass.py", timeout=960)
    row = dict(pt=ts(), ok=not stale and fp_rc in (0, None), stale=stale, targets=rows,
               freshness_pass_rc=fp_rc, freshness_pass_tail=(fp_out + fp_err)[-600:], llm_calls=0)
    append_jsonl("research/data_guardian/freshness_local.jsonl", row)
    if stale or fp_rc not in (0, None):
        alert("data_freshness_check", "stale=%s freshness_pass_rc=%s" % (stale, fp_rc))
    return 0, {"ok": row["ok"], "stale": stale, "freshness_pass_rc": fp_rc, "llm_calls": 0}


def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0


def job_risk_bankroll_audit():
    path = os.path.join(REPO, "data/real_kalshi_combos.jsonl")
    today = now_pt().date()
    placed, settled = [], []
    bad = 0
    for line in open(path, errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            j = json.loads(line)
        except Exception:
            bad += 1; continue
        if j.get("event") == "settlement":
            settled.append(j)
        elif j.get("event") in (None, "accept_fill", "accept_fill_reconstructed") and (j.get("stake") is not None or j.get("cost") is not None):
            placed.append(j)
    dd = {}
    for j in settled:  # dedupe settlements by ticket (keep latest grading)
        dd[j.get("ref_id") or j.get("ticker") or id(j)] = j
    settled = list(dd.values())

    def d_of(s, fallback=None):
        try:
            return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(PT).date()
        except Exception:
            try:
                return datetime.fromisoformat(str(fallback)).date()
            except Exception:
                return None
    stl = sorted(settled, key=lambda j: str(j.get("graded_at") or j.get("settled_time") or ""))
    cum, peak, mdd = 0.0, 0.0, 0.0
    for j in stl:
        cum += _f(j.get("pnl")); peak = max(peak, cum); mdd = min(mdd, cum - peak)
    def pnl_since(days):
        return round(sum(_f(j.get("pnl")) for j in stl if (d_of(j.get("settled_time") or j.get("graded_at"), j.get("slate_date")) or today) >= today - timedelta(days=days)), 2)
    staked_today = round(sum(_f(j.get("stake") or j.get("cost")) for j in placed if d_of(j.get("placed_at"), j.get("slate_date")) == today), 2)
    staked_7d = round(sum(_f(j.get("stake") or j.get("cost")) for j in placed if (d_of(j.get("placed_at"), j.get("slate_date")) or today) >= today - timedelta(days=7)), 2)
    wins = sum(1 for j in stl if j.get("won"))
    row = dict(pt=ts(), n_placed=len(placed), n_settlements=len(stl), wins=wins, bad_lines=bad,
               staked_today_usd=staked_today, staked_7d_usd=staked_7d, settled_pnl_today_usd=pnl_since(0),
               settled_pnl_7d_usd=pnl_since(7), settled_pnl_cum_usd=round(cum, 2), max_drawdown_usd=round(mdd, 2),
               current_drawdown_usd=round(cum - peak, 2), llm_calls=0)
    append_jsonl("research/risk_bankroll/audit_local.jsonl", row)
    return 0, {k: row[k] for k in ("n_placed", "n_settlements", "staked_today_usd", "settled_pnl_7d_usd", "current_drawdown_usd")}


SECRET_PATTERNS = [re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"), re.compile(r"\bsk-[A-Za-z0-9_-]{32,}")]
KNOWN_LARGE = {"data/real_kalshi_combos.jsonl"}  # pre-existing tracked ledger (~14 MB), reported as info
SECRET_ENV = ["OPENCODE_API_KEY", "KALSHI_API_KEY_ID", "DEEPSEEK_API_KEY", "ODDS_API_KEY", "ROUTINE_WEBHOOK_SECRET_39FEC49F85C0"]


def job_compliance_audit():
    findings = []
    # 1) opencode snapshots disabled + no snapshot dir
    cfgp = os.path.expanduser("~/.config/opencode/opencode.jsonc")
    try:
        cfg = re.sub(r",\s*([}\]])", r"\1", re.sub(r"(?m)^\s*//.*$", "", open(cfgp).read()))
        cj = json.loads(cfg)
        if cj.get("snapshots") is not False or cj.get("snapshot") is not False:
            findings.append("opencode.jsonc snapshots not false")
    except Exception as e:
        findings.append("opencode.jsonc unreadable: %s" % type(e).__name__)
    snap = os.path.expanduser("~/.local/share/opencode/snapshot")
    if os.path.exists(snap):
        findings.append("opencode snapshot dir exists")
    # 2) no pushes: remote-tracking ref must not move vs stored baseline
    rc, out, _ = sh("git for-each-ref --format='%(refname) %(objectname)' refs/remotes", timeout=60)
    remotes = out.strip()
    st = load_state().get("jobs", {}).get("compliance_audit", {})
    base = st.get("remote_refs_baseline")
    if base is None:
        update_job_state("compliance_audit", remote_refs_baseline=remotes)
    elif base != remotes:
        findings.append("remote-tracking refs changed since baseline (possible push/fetch)")
    # 3) leaked secrets in files modified in the last 7h (text, <5MB) under research/, logs, ~/.config/opencode
    env_vals = [os.environ.get(k) for k in SECRET_ENV if os.environ.get(k) and len(os.environ.get(k)) >= 12]
    roots = [os.path.join(REPO, "research"), os.path.join(REPO, "scripts"), os.path.expanduser("~/.config/opencode"),
             os.path.expanduser("~/.local/share/opencode/log")]
    cutoff = time.time() - 7 * 3600
    leaks, scanned = [], 0
    for root in roots:
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in (".git", "__pycache__", "node_modules")]
            for fn in fns:
                p = os.path.join(dp, fn)
                if fn.endswith((".db", ".db-wal", ".db-shm", ".parquet", ".pkl", ".png", ".zst", ".gz")):
                    continue
                try:
                    if os.path.getmtime(p) < cutoff or os.path.getsize(p) > 5 * 1024 * 1024:
                        continue
                    txt = open(p, errors="ignore").read()
                except Exception:
                    continue
                scanned += 1
                if any(v in txt for v in env_vals) or any(rx.search(txt) for rx in SECRET_PATTERNS):
                    leaks.append(os.path.relpath(p, REPO) if p.startswith(REPO) else p)
    if leaks:
        findings.append("possible secret in %d file(s): %s" % (len(leaks), leaks[:10]))
    # 4) protected DB writes by OpenCode sessions (scan recent opencode tool logs for write SQL on protected DBs)
    wr = re.compile(r"(master|odds_hist|pm|snapshots)\.db[^\n]{0,300}?(INSERT|UPDATE|DELETE|VACUUM|wal_checkpoint|DROP)", re.I)
    for p in glob.glob(os.path.join(LOGS, "opencode_*.log")) + glob.glob(os.path.join(LOGS, "cron_*.oc.log")):
        try:
            if os.path.getmtime(p) < cutoff:
                continue
            with open(p, "rb") as f:
                f.seek(max(0, os.path.getsize(p) - 3000000))
                txt = f.read().decode(errors="replace")
            for line in txt.splitlines():
                if '"tool":"bash"' in line and wr.search(line) and "mode=ro" not in line:
                    findings.append("possible protected-DB write in %s" % os.path.basename(p)); break
        except Exception:
            continue
    # 5) git: staged/committed files > 5MB in last 10 local commits
    rc, out, _ = sh("git log -10 --name-only --format=", timeout=60)
    known_large = []
    for f in set(out.split()):
        rc2, sz, _ = sh(["git", "cat-file", "-s", "HEAD:" + f], timeout=30)
        try:
            big = int(sz.strip()) > 5 * 1024 * 1024
        except Exception:
            big = False
        if big:
            (known_large if f in KNOWN_LARGE else findings).append("committed file >5MB: %s" % f)
    row = dict(pt=ts(), ok=not findings, findings=findings, info_known_large=known_large, files_scanned=scanned, llm_calls=0)
    append_jsonl("research/memory_keeper/compliance_local.jsonl", row)
    if findings:
        alert("compliance_audit", "; ".join(findings)[:800])
    return 0, {"ok": row["ok"], "findings": findings, "files_scanned": scanned, "llm_calls": 0}


# ---------------------------------------------------------------- Tier B jobs
def job_idea_tree_growth():
    rc, out, err = sh("python3 research/idea_tree/grow.py --check", timeout=120)
    rc2, top, _ = sh("python3 research/idea_tree/grow.py --json --top 6", timeout=120)
    entry = "\n## %s (local scheduler)\n- grow.py --check rc=%s\n" % (ts(), rc)
    ran, orc, info = run_opencode_light("idea_tree_growth", (
        "Grow the internal idea tree in research/idea_tree (centered on hitting big parlays and getting more accurate). "
        "Read research/idea_tree/grow.py's docstring for the --add JSON format. Most promising leaves right now:\n%s\n\n"
        "Using only evidence already in research/freebuff_runs/MASTER_FINDINGS.md and research/idea_tree/TREE.md, write 3-6 "
        "concrete, testable child nodes to research/idea_tree/proposals_%s.json and add them with "
        "python3 research/idea_tree/grow.py --add <that file>. Then run python3 research/idea_tree/grow.py --check." %
        (top[-3000:], now_pt().strftime("%Y%m%d"))), timeout=900)
    rc3, _, _ = sh("python3 research/idea_tree/grow.py --check && python3 research/idea_tree/grow.py --render", timeout=180)
    entry += "- OpenCode pass: ran=%s rc=%s info=%s\n- post check+render rc=%s\n" % (ran, orc, json.dumps(info), rc3)
    open(os.path.join(REPO, "research/idea_tree/GROWTH_LOG.md"), "a").write(entry)
    h = git_commit_only(["research/idea_tree/tree.jsonl", "research/idea_tree/TREE.md", "research/idea_tree/GROWTH_LOG.md"] +
                        [os.path.relpath(p, REPO) for p in glob.glob(os.path.join(REPO, "research/idea_tree/proposals_*.json"))],
                        "idea tree: local scheduler growth pass %s" % now_pt().strftime("%b %-d"))
    return (0 if rc3 == 0 else 1), {"ran_llm": ran, "info": info, "commit": h}


def job_bug_hunt():
    errs = []
    for p in glob.glob(os.path.join(REPO, "research/**/logs/*.log"), recursive=True)[:400] + \
             glob.glob(os.path.join(REPO, "logs/*.log")):
        try:
            if time.time() - os.path.getmtime(p) > 24 * 3600 or os.path.getsize(p) == 0:
                continue
            with open(p, "rb") as f:
                f.seek(max(0, os.path.getsize(p) - 30000))
                tail = f.read().decode(errors="replace")
            n = len(re.findall(r"Traceback \(most recent call last\)", tail))
            if n:
                errs.append((n, os.path.relpath(p, REPO)))
        except Exception:
            continue
    errs.sort(reverse=True)
    out = "research/bugs/local_bug_hunt_%s.md" % now_pt().strftime("%Y%m%d")
    if not errs:
        open(os.path.join(REPO, out), "a").write("# Local bug hunt %s\nNo tracebacks in log tails modified in the last 24h. 0 LLM calls.\n" % ts())
        h = git_commit_only([out], "bugs: local scheduler bug hunt %s (clean)" % now_pt().strftime("%b %-d"))
        return 0, {"tracebacks": 0, "llm_calls": 0, "commit": h}
    ran, rc, info = run_opencode_light("bug_hunt", (
        "Daily bug hunt for /workspace/master-betting. Log files with Python tracebacks in the last 24h (count, path):\n%s\n\n"
        "For the top 5: read the traceback tail and the offending code, identify root cause, and write a concise report to %s "
        "with root cause, exact minimal patch (unified diff) and a one-line test command per bug. Do not edit live/protected "
        "code; you may apply a patch only to scripts under research/ that are clearly not live trading/recorder code, and list "
        "every file you changed at the end of the report." % (json.dumps(errs[:15]), out)), timeout=1200)
    h = git_commit_only([out], "bugs: local scheduler bug hunt %s" % now_pt().strftime("%b %-d"))
    return 0, {"tracebacks_files": len(errs), "ran_llm": ran, "info": info, "commit": h}



DISCOVERY_SEED_SUBS = ["learnmachinelearning", "MachineLearning", "algotrading", "quant", "statistics", "datascience",
                       "nbaanalytics", "Kalshi", "PredictionMarkets", "sportsbook"]
DISCOVERY_UA = "Mozilla/5.0 (X11; Linux x86_64) master-betting-research/1.0 (read-only, daily)"
DISC_DIR = os.path.join(REPO, "research/discovery")
SOURCES_JSON = os.path.join(DISC_DIR, "sources.json")
# Note (Dec 16 2026 ~9:40 PM PT, checked from the box): reddit.com .json returned HTTP 403 (login wall) and top.rss
# returned HTTP 429 to plain requests, so Reddit statuses are recorded per run and the LLM leans on HN / arXiv /
# GitHub / Kaggle / blogs when Reddit is blocked. Every fetch status is stored in sources.json.


def _get(url, timeout=15):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": DISCOVERY_UA, "Accept": "application/json, application/atom+xml, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(2_000_000).decode(errors="replace")


def _prefetch(topics):
    """Cheap plain-HTTP digest (0 LLM tokens) to seed the self-directed OpenCode pass."""
    import urllib.parse, xml.etree.ElementTree as ET
    dig, status = [], {}
    for sub in DISCOVERY_SEED_SUBS:
        key = "reddit:r/" + sub
        try:
            code, body = _get("https://www.reddit.com/r/%s/top.json?t=week&limit=10&raw_json=1" % sub)
            for ch in json.loads(body).get("data", {}).get("children", []):
                d = ch.get("data", {})
                dig.append({"src": key, "title": d.get("title"), "score": d.get("score"),
                            "url": "https://www.reddit.com" + (d.get("permalink") or "")})
            status[key] = code
        except Exception as e:
            status[key] = getattr(e, "code", type(e).__name__)
        time.sleep(1)
        if all(str(v) in ("403", "429") for v in status.values()) and len(status) >= 2:
            for s2 in DISCOVERY_SEED_SUBS[len(status):]:
                status["reddit:r/" + s2] = "skipped_after_blocks"
            break
    for t in topics[:4]:
        q = urllib.parse.quote(t)
        try:
            code, body = _get("https://hn.algolia.com/api/v1/search?query=%s&tags=story&hitsPerPage=5" % q)
            for h in json.loads(body).get("hits", []):
                dig.append({"src": "hn", "q": t, "title": h.get("title"), "points": h.get("points"),
                            "url": h.get("url") or "https://news.ycombinator.com/item?id=%s" % h.get("objectID")})
            status["hn"] = code
        except Exception as e:
            status["hn"] = getattr(e, "code", type(e).__name__)
        try:
            code, body = _get("https://export.arxiv.org/api/query?search_query=all:%s&sortBy=submittedDate&max_results=5" % q)
            ns = {"a": "http://www.w3.org/2005/Atom"}
            for e in ET.fromstring(body).findall("a:entry", ns):
                dig.append({"src": "arxiv", "q": t, "title": " ".join((e.findtext("a:title", "", ns) or "").split()),
                            "url": e.findtext("a:id", "", ns), "summary": " ".join((e.findtext("a:summary", "", ns) or "").split())[:400]})
            status["arxiv"] = code
        except Exception as e:
            status["arxiv"] = getattr(e, "code", type(e).__name__)
        try:
            code, body = _get("https://api.github.com/search/repositories?q=%s&sort=stars&per_page=5" % q)
            for g in json.loads(body).get("items", []):
                dig.append({"src": "github", "q": t, "title": g.get("full_name"), "stars": g.get("stargazers_count"),
                            "url": g.get("html_url"), "summary": (g.get("description") or "")[:200]})
            status["github"] = code
        except Exception as e:
            status["github"] = getattr(e, "code", type(e).__name__)
        time.sleep(1)
    return dig, status


def _gap_topics():
    """Rotate gap topics; the LLM re-prioritises from MASTER_FINDINGS + queue.json itself."""
    base = ["probability calibration", "copula parlay", "sports betting machine learning", "prediction markets",
            "Kelly criterion", "survival analysis sports", "win probability model", "conformal prediction",
            "NBA player props", "model stacking calibration"]
    k = now_pt().toordinal() % len(base)
    return base[k:] + base[:k]


def _register_queue(hyps, prefix, authored_by, src_note, max_n=3):
    """Create <prefix>-NNN queue prompts + queue.json entries under the shared claim lock."""
    qdir = os.path.join(BASE, "queue")
    qjson = os.path.join(qdir, "queue.json")
    made, files = [], []
    with open(os.path.join(qdir, ".claim.lock"), "a+") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        q = json.load(open(qjson))
        nums = [int(m.group(1)) for it in q.get("items", []) for m in [re.match(prefix + r"-(\d+)", it.get("id", ""))] if m]
        nxt = max(nums + [0]) + 1
        for h in hyps[:max_n]:
            if not isinstance(h, dict) or not h.get("hypothesis"):
                continue
            slug = re.sub(r"[^a-z0-9]+", "_", str(h.get("slug") or h.get("title") or "idea").lower()).strip("_")[:40] or "idea"
            rid = "%s-%03d" % (prefix, nxt); nxt += 1
            fn = "%s_%s.txt" % (rid, slug)
            rep = "research/freebuff_runs/%s_%s.md" % (rid.lower().replace("-", ""), slug)
            body = ("%s: %s\n\nSource: %s. Source URLs: %s\n\nHypothesis: %s\n\nTest plan: %s\n\n"
                    "Requirements: strict walk-forward out-of-sample on multi-season data (no Nov 28-29 fitting), clustered "
                    "95%% CIs, BH/Holm multiple-testing correction, n_days >= 14, compare against the current production "
                    "baseline, fee/RFQ-haircut survival. Read-only DBs (?mode=ro). Write the report to %s with a verdict line "
                    "(EDGE / DEPLOYABLE FIX / NO EDGE / INCONCLUSIVE).\n" % (rid, h.get("title"), src_note,
                    h.get("source_urls"), h.get("hypothesis"), h.get("test_plan"), rep))
            open(os.path.join(qdir, fn), "w").write(body)
            q.setdefault("items", []).append({"id": rid, "priority": 40, "status": "queued", "domain": "discovery",
                                              "title": h.get("title"), "prompt_file": "research/freebuff_runs/queue/" + fn,
                                              "output_report": rep, "authored_by": authored_by,
                                              "created_pt": now_pt().isoformat(timespec="seconds")})
            made.append(rid); files.append("research/freebuff_runs/queue/" + fn)
        q["updated_pt"] = now_pt().strftime("%Y-%m-%dT%H:%M:%S%z")
        tmp = qjson + ".cron.tmp"
        json.dump(q, open(tmp, "w"), indent=2)
        os.replace(tmp, qjson)
    return made, files


def job_broad_discovery_research():
    day = now_pt().strftime("%Y-%m-%d")
    os.makedirs(DISC_DIR, exist_ok=True)
    # budget gate first so a held day costs nothing (not even fetches)
    u = opencode_usage.get_usage(max_age=30, force=True)
    if (u.get("rolling_pct") or 100) >= 65 or u.get("limit_seen_30m"):
        return 0, {"skip": "budget gate", "rolling_pct": u.get("rolling_pct"), "llm_calls": 0}
    try:
        sources = json.load(open(SOURCES_JSON))
    except Exception:
        sources = {"created_pt": ts(), "sources": {}}
    dig, status = _prefetch(_gap_topics())
    for k, v in status.items():
        s = sources["sources"].setdefault(k, {"first_seen": day, "signal": None, "notes": ""})
        s["last_status"] = v; s["last_checked"] = day
    json.dump(sources, open(SOURCES_JSON, "w"), indent=1)
    digest = "research/discovery/%s_prefetch.json" % day
    json.dump({"statuses": status, "items": dig}, open(os.path.join(REPO, digest), "w"), indent=1)
    report = "research/discovery/%s_discovery.md" % day
    hyp = "research/discovery/%s_experiments.json" % day
    backup = open(SOURCES_JSON).read()
    ran, rc, info = run_opencode_light("broad_discovery_research", (
        "You are OpenCode Discovery, a self-directed research scout for a sports-betting model (Kalshi parlays, Dabble slips; "
        "goal: real out-of-sample edge on big parlays and better calibration).\n"
        "1) FIRST read research/freebuff_runs/MASTER_FINDINGS.md and research/freebuff_runs/queue/queue.json (titles/status "
        "only) to find our biggest current research gaps and recent wins/losses.\n"
        "2) Read %s (a cheap pre-fetched digest of Reddit / Hacker News / arXiv / GitHub with fetch statuses; Reddit often "
        "returns 403/429 from this box) and research/discovery/sources.json (sources we track with signal quality).\n"
        "3) Decide yourself what to search. Use webfetch on at most 8 pages across arXiv/SSRN papers, Kaggle winning "
        "solutions, GitHub ML/quant repos, Hacker News, sports-analytics/quant blogs, and Reddit (seed subs: %s; also look "
        "for NEW relevant subreddits/sources). No logins, no paid APIs.\n"
        "4) Write %s: dated distilled findings, each with a source URL and why it matters for one of our gaps.\n"
        "5) Update research/discovery/sources.json in place (valid JSON; keep existing keys): add newly discovered sources "
        "under \"sources\" with {\"first_seen\",\"signal\":\"high|medium|low\",\"notes\"} and adjust signal of ones you used.\n"
        "6) Write ONLY a JSON list of 2-3 concrete, testable multi-season experiments to %s, each "
        "{\"slug\",\"title\",\"hypothesis\",\"test_plan\",\"source_urls\"}, not duplicating queue.json titles. Do NOT edit any "
        "queue files yourself." % (digest, ", ".join("r/" + s for s in DISCOVERY_SEED_SUBS), report, hyp)),
        timeout=1500, max_rolling=65.0)
    try:
        json.load(open(SOURCES_JSON))
    except Exception:
        open(SOURCES_JSON, "w").write(backup)
        info = dict(info or {}, sources_json="invalid after LLM; restored")
    made, files = [], []
    try:
        hyps = json.load(open(os.path.join(REPO, hyp)))
        if isinstance(hyps, list):
            made, files = _register_queue(hyps, "DISC", "OpenCode Discovery", report)
    except Exception as e:
        info = dict(info or {}, experiments_parse_error=type(e).__name__)
    paths = ["research/discovery/sources.json", digest, report, hyp, "research/freebuff_runs/queue/queue.json"] + files
    h = git_commit_only(paths, "discovery: daily broad research %s (%s)" % (day, ",".join(made) or "none queued"))
    return 0, {"prefetch_items": len(dig), "statuses": status, "ran_llm": ran, "info": info, "queued": made, "commit": h}



def job_github_code_scout():
    """Daily $0 GitHub repo/library scout (github_code_scout.py; OpenCode $0 free models only, no Go Plus quota)."""
    rc, out, err = sh([sys.executable, os.path.join(BASE, "github_code_scout.py")], timeout=3600)
    summ = {}
    for line in out.splitlines():
        if line.startswith("SUMMARY "):
            try:
                summ = json.loads(line[8:])
            except Exception:
                pass
    return rc, dict(summ or {}, stderr_tail=err[-300:] if rc else "")


# ---------------------------------------------------------------- schedule
JOBS = {
    # name: (func, schedule) ; schedule = {"at": ["HH:MM", ...]} or {"every_h": N}
    "game_lines_capture": (job_game_lines_capture, {"at": ["10:00", "16:00"]}, "A"),
    "offfeed_keepalive": (job_offfeed_keepalive, {"every_h": 3}, "A"),
    "box_health_check": (job_box_health_check, {"every_h": 3}, "A"),
    "data_freshness_check": (job_data_freshness_check, {"at": ["08:00", "11:00", "14:30", "17:30"]}, "A"),
    "idea_tree_growth": (job_idea_tree_growth, {"at": ["10:17"]}, "B"),
    "bug_hunt": (job_bug_hunt, {"at": ["03:00"]}, "B"),
    "risk_bankroll_audit": (job_risk_bankroll_audit, {"every_h": 6}, "A"),
    "compliance_audit": (job_compliance_audit, {"every_h": 6}, "A"),
    "broad_discovery_research": (job_broad_discovery_research, {"at": ["11:00"]}, "B"),
    "github_code_scout": (job_github_code_scout, {"at": ["13:30"]}, "F"),  # $0 free models only
}
ALERT_ON_CONSEC = {"game_lines_capture": 2, "offfeed_keepalive": 2}


def run_job(name):
    func = JOBS[name][0]
    t0 = time.time()
    update_job_state(name, running=True, started_pt=ts())
    try:
        rc, info = func()
    except Exception as e:
        rc, info = 99, {"exception": repr(e), "tb": traceback.format_exc()[-800:]}
    js = load_state().get("jobs", {}).get(name, {})
    consec = 0 if rc == 0 else js.get("consec_fail", 0) + 1
    update_job_state(name, running=False, last_run_ts=time.time(), last_run_pt=ts(), last_rc=rc, consec_fail=consec,
                     last_info=info, last_elapsed_s=int(time.time() - t0))
    log("job", name, "rc=%s" % rc, "elapsed=%ss" % int(time.time() - t0), json.dumps(info, default=str)[:600])
    if rc != 0 and consec >= ALERT_ON_CONSEC.get(name, 1):
        alert(name, "failed %d consecutive time(s) rc=%s" % (consec, rc), info=info)
    return rc


def due(name, js, now):
    sched = JOBS[name][1]
    last = js.get("last_run_ts", 0)
    if "every_h" in sched:
        return time.time() - last >= sched["every_h"] * 3600
    for hm in sched["at"]:
        h, m = map(int, hm.split(":"))
        slot = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if slot <= now < slot + timedelta(hours=2) and last < slot.timestamp():
            return True
    return False


def main_loop():
    lockf = open(os.path.join(LOGS, "opencode_cron.lock"), "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another opencode_cron.py holds the lock; exiting", file=sys.stderr)
        return 1
    open(os.path.join(LOGS, "opencode_cron.pid"), "w").write(str(os.getpid()) + "\n")
    log("opencode_cron start pid=%d jobs=%s" % (os.getpid(), ",".join(JOBS)))
    with _lock:
        st = load_state()
        for name, js in st.get("jobs", {}).items():
            js["running"] = False
        save_state(st)
    stop = {"flag": False}
    signal.signal(signal.SIGTERM, lambda *a: stop.update(flag=True))
    threads = {}
    last_hb = 0
    while not stop["flag"]:
        try:
            now = now_pt()
            st = load_state()
            for name in JOBS:
                if name in threads and threads[name].is_alive():
                    continue
                if due(name, st.get("jobs", {}).get(name, {}), now):
                    # serialise Tier B OpenCode jobs: never two LLM jobs at once
                    if JOBS[name][2] in ("B", "F") and any(JOBS[n][2] in ("B", "F") and t.is_alive() for n, t in threads.items()):
                        continue
                    t = threading.Thread(target=run_job, args=(name,), daemon=True, name=name)
                    threads[name] = t
                    t.start()
                    log("started", name)
            if time.time() - last_hb >= 1800:
                log("heartbeat alive_jobs=%s" % [n for n, t in threads.items() if t.is_alive()])
                last_hb = time.time()
        except Exception as e:
            log("ERROR loop", repr(e))
        time.sleep(30)
    log("opencode_cron stopping")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--job")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for n, (f, s, tier) in JOBS.items():
            print(n, tier, s)
        sys.exit(0)
    if a.once:
        if a.job not in JOBS:
            print("unknown job; use --list", file=sys.stderr); sys.exit(2)
        rc = run_job(a.job)
        print(json.dumps(load_state()["jobs"][a.job].get("last_info"), default=str)[:1500])
        sys.exit(rc)
    sys.exit(main_loop())
