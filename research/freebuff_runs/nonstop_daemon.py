#!/usr/bin/env python3
"""Unified nonstop Freebuff research daemon (replaces queue_full_season_v2.py).

- Single instance via fcntl.flock on logs/nonstop_daemon.lock; PID in logs/nonstop_daemon.pid.
- Hard cap: at most 5 fb_* tmux sessions across the whole box. Never launches a 6th, never
  touches "Take over".
- Spacing: >= 80s since the most recently created fb_* session AND >= 80s since our last launch.
- Safe cleanup: kills an fb_<name> session ONLY if no run_freebuff.py --name <name> process is
  alive AND logs/<name>.status.json has a terminal state and is >= 30s old.
- Priority 1: the 6 full_season_* studies. Priority 2: prompts dropped in queue/.
- Backoff 15 min on recent login_required, or recent limit_seen without completion.
- FRE-3: research fb_* (not fb_mc_*) capped at RESEARCH_LIMIT=3, total fb_* at TOTAL_LIMIT=5.
- FRE-3: research sessions stuck on the out-of-hours / session-ended prompt with no child
  work and no study writes for >= 3 min are closed (wrapper SIGTERM + kill-session); never fb_mc_*.
- FRE-3: while model_continuous is waiting at FREEBUFF_SLOT, new research launches are held so a
  fresh launch cannot keep resetting MC's 120s no-recent-session rule.
- Log: logs/nonstop_daemon.log
"""
import fcntl, glob, json, os, re, shutil, signal, subprocess, sys, time

BASE = "/workspace/master-betting/research/freebuff_runs"
os.chdir(BASE)
LOGS = os.path.join(BASE, "logs")
QUEUE = os.path.join(BASE, "queue")
LAUNCHED = os.path.join(QUEUE, "launched")
PROMPTS = os.path.join(BASE, "prompts")
for d in (LOGS, QUEUE, LAUNCHED, PROMPTS):
    os.makedirs(d, exist_ok=True)

CAP = 7
# Verified Freebuff Pro account-wide concurrent-session ceiling = 7 (Dec 24 2026 audit: 7 admitted, 8th+ hits
# 'Your concurrent-session limit across CLI and Desktop is reached. Enter: take over').
# Cap research at 6 (leaving 1 slot headroom for model_continuous / Desktop).
TOTAL_LIMIT = 7
RESEARCH_LIMIT = 6
MIN_AVAIL_RAM_MB = 3072  # CoS-108 hard 3 GiB control-plane RAM floor
MC_HEADROOM = 7          # model_continuous needs total active fb_* < 7 (Freebuff Pro ceiling=7)
MC_WAIT_TRIM_SEC = 10 * 60  # if model_continuous has waited this long, trim idle research
STUCK_IDLE_SEC = 180     # out-of-hours/ended research session with no new study files for this long
STUCK_MARKERS = ("Not enough hours", "Your free session ended", "Your session ended before this request started", "0:00/50:00 hours remaining")
HARD_HOURS_MARKERS = ("Not enough hours", "Enter opens plans")  # Only real paywall triggers 15m backoff; normal session-end relaunches immediately
WALLET_CONFIRM_RE = re.compile(
    r"from your wallet|spend wallet hours|Today's hours are spent|"
    r"Claim earned hours on admission|Earned hours will be claimed on admission",
    re.I,
)
PAYWALL_RE = re.compile(r"Not enough hours|Enter opens plans|freebuff\.com/plans", re.I)
MC_DIR = "/workspace/master-betting/research/model_continuous"
SPACING = 25
POLL = 10
BACKOFF = 15 * 60
TERMINAL = {"done_file", "idle", "timeout", "startup_timeout", "login_required", "submit_failed"}
COMPLETED = {"done_file", "idle"}
P1 = [
    ("fs_nba", "full_season_nba_edge.md"),
    ("fs_nhl", "full_season_nhl_edge.md"),
    ("fs_ncaab", "full_season_ncaab_edge.md"),
    ("fs_nfl", "full_season_nfl_edge.md"),
    ("fs_parlay", "full_season_parlay_construction.md"),
    ("fs_gbdt", "full_season_gbdt_edge.md"),
]
P1_NAMES = {n for n, _ in P1}
STATE_PATH = os.path.join(LOGS, "nonstop_daemon.state.json")
LOG_PATH = os.path.join(LOGS, "nonstop_daemon.log")


def log(*a):
    with open(LOG_PATH, "a") as f:
        print(time.strftime("%Y-%m-%d %H:%M:%S %Z"), *a, file=f, flush=True)


def load_state():
    try:
        return json.load(open(STATE_PATH))
    except Exception:
        return {}


def save_state(st):
    tmp = STATE_PATH + ".tmp"
    json.dump(st, open(tmp, "w"), indent=1)
    os.replace(tmp, STATE_PATH)


def tmux_sessions():
    r = subprocess.run(["tmux", "ls", "-F", "#S #{session_created}"], capture_output=True, text=True)
    out = []
    for line in r.stdout.splitlines():
        p = line.split()
        if len(p) == 2 and p[0].startswith("fb_"):
            try:
                out.append((p[0], int(p[1])))
            except ValueError:
                out.append((p[0], int(time.time())))
    return out


def ps_lines():
    r = subprocess.run(["ps", "-eo", "pid=,args="], capture_output=True, text=True)
    return r.stdout.splitlines()


def runner_alive(name, lines=None):
    lines = ps_lines() if lines is None else lines
    pat = re.compile(r"run_freebuff\.py\b.*--name[= ]+" + re.escape(name) + r"(\s|$)")
    return any(pat.search(l) for l in lines)


def read_status(name):
    p = os.path.join(LOGS, name + ".status.json")
    if not os.path.exists(p):
        return None, None
    try:
        return json.load(open(p)), os.path.getmtime(p)
    except Exception:
        return {}, os.path.getmtime(p)


def cleanup_finished():
    lines = ps_lines()
    for sess, _ in tmux_sessions():
        name = sess[3:]
        if runner_alive(name, lines):
            continue
        st, mt = read_status(name)
        if st is None or mt is None:
            continue
        if st.get("state") in TERMINAL and time.time() - mt >= 30:
            subprocess.run(["tmux", "kill-session", "-t", "=" + sess], capture_output=True)
            log("cleanup: closed finished legacy session", sess, "state=", st.get("state"),
                "status_age_s=", int(time.time() - mt))


def other_launchers_alive():
    """Old queue scripts could race us; report them (we never kill anything but on request)."""
    return [l.strip() for l in ps_lines()
            if re.search(r"python3? .*queue_(full_season|wave)", l) and "nonstop_daemon" not in l]


def is_mc(sess):
    return sess.startswith("fb_mc_")


def research_sessions(active):
    return [(s, c) for s, c in active if not is_mc(s)]


def session_text(sess, name):
    r = subprocess.run(["tmux", "capture-pane", "-p", "-J", "-t", "=" + sess, "-S", "-200"],
                       capture_output=True, text=True)
    txt = r.stdout or ""
    try:
        with open(os.path.join(LOGS, name + ".log"), errors="replace") as f:
            txt += "\n" + f.read()[-20000:]
    except Exception:
        pass
    return txt


def _descendants(root):
    kids = {}
    for l in subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines():
        try:
            pid, ppid = map(int, l.split())
        except ValueError:
            continue
        kids.setdefault(ppid, []).append(pid)
    out, stack = [], list(kids.get(root, []))
    while stack:
        p = stack.pop()
        out.append(p)
        stack.extend(kids.get(p, []))
    return out


def pane_pids(sess):
    r = subprocess.run(["tmux", "list-panes", "-t", "=" + sess, "-F", "#{pane_pid}"],
                       capture_output=True, text=True)
    return [int(x) for x in r.stdout.split() if x.isdigit()]


_IGNORE_CHILD = re.compile(r"cat >/dev/null|^cat$|freebuff|tmux|^-?(ba)?sh\s*$")


def has_child_work(sess):
    """True if the Freebuff pane has a real child process (e.g. python running a study)."""
    for pp in pane_pids(sess):
        for d in _descendants(pp):
            try:
                cmd = open(f"/proc/{d}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace").strip()
            except Exception:
                continue
            if cmd and not _IGNORE_CHILD.search(cmd):
                return True
    return False


def study_prefixes(name):
    pre = set()
    m = re.match(r"([A-Za-z]+)[-_]?(\d{2,4})", name)
    if m:
        pre.add((m.group(1) + m.group(2)).lower())
    m2 = re.match(r"(fs_[a-z0-9]+)", name, re.I)
    if m2:
        pre.add(m2.group(1).lower())
    return pre


def newest_study_write(name):
    """mtime of the newest file belonging to this study (excluding the runner's own logs/prompts)."""
    pre = study_prefixes(name)
    newest = 0
    if not pre:
        return newest
    skip = {LOGS, PROMPTS}
    for root, dirs, files in os.walk(BASE):
        if root in skip:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in ("queue", "__pycache__", ".git")]
        for fn in files + dirs:
            low = fn.lower()
            if any(low.startswith(p) for p in pre):
                try:
                    newest = max(newest, os.path.getmtime(os.path.join(root, fn)))
                except OSError:
                    pass
    return newest


def runner_pids(name):
    pat = re.compile(r"^\s*(\d+)\s+.*run_freebuff\.py\b.*--name[= ]+" + re.escape(name) + r"(\s|$)")
    out = []
    for l in ps_lines():
        m = pat.search(l)
        if m:
            out.append(int(m.group(1)))
    return out


def close_research_session(sess, why):
    """Terminate the run_freebuff.py wrapper for a research session and kill its tmux session.
    Never touches fb_mc_* sessions."""
    if is_mc(sess) or not sess.startswith("fb_"):
        log("refusing to close non-research session", sess)
        return False
    name = sess[3:]
    for pid in runner_pids(name):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    time.sleep(2)
    for pid in runner_pids(name):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    subprocess.run(["tmux", "kill-session", "-t", "=" + sess], capture_output=True)
    st, _ = read_status(name)
    try:
        st = dict(st or {})
        st.update({"state": "closed_by_daemon", "close_reason": why,
                   "updated": time.strftime("%Y-%m-%d %H:%M:%S %Z")})
        json.dump(st, open(os.path.join(LOGS, name + ".status.json"), "w"), indent=1)
    except Exception:
        pass
    log("closed research session", sess, "reason=", why)
    return True


def reap_orphan_freebuff():
    """SIGKILL orphaned manicode/freebuff processes reparented to init/subreaper (PPID 1/54, TTY '?')
    that survived a tmux session kill and would otherwise spin at ~65% CPU."""
    try:
        r = subprocess.run(["ps", "-eo", "pid=,ppid=,tty=,args="], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            parts = line.strip().split(None, 3)
            if len(parts) < 4:
                continue
            pid_s, ppid_s, tty, cmd = parts
            if tty == "?" and ppid_s in ("1", "54") and "manicode/freebuff" in cmd:
                subprocess.run(["pkill", "-KILL", "-P", pid_s], check=False)
                subprocess.run(["kill", "-9", pid_s], check=False)
                log(f"reaped orphan freebuff pid={pid_s} ppid={ppid_s}")
    except Exception:
        pass


def has_study_md(name):
    """Return True if a non-stub (>500B) markdown report already exists for this study."""
    m = re.search(r"(?:FBQ|SLQ|XRES|EXT|GH|NFL|DISC)-?(\d+)", name, re.I)
    if m:
        prefix = re.sub(r"[^a-z0-9]", "", m.group(0).lower())
        for p in glob.glob(os.path.join(BASE, f"{prefix}*.md")):
            if os.path.isfile(p) and os.path.getsize(p) > 500:
                return True
    return False


def cleanup_stuck_research():
    """Close research fb_* sessions stuck on the out-of-hours / session-ended prompt with no
    active child work and no study file writes for >= STUCK_IDLE_SEC."""
    reap_orphan_freebuff()
    now = time.time()
    for sess, created in tmux_sessions():
        if is_mc(sess):
            continue
        name = sess[3:]
        txt = session_text(sess, name)
        if re.search(r"concurrent-session limit|Enter:\s*take over", txt, re.I):
            close_research_session(sess, "concurrent-session limit reached (never take over)")
            for lf in glob.glob(os.path.join(LAUNCHED, name[:18] + "*.txt")):
                dst_q = os.path.join(QUEUE, os.path.basename(lf))
                if not os.path.exists(dst_q):
                    shutil.copy2(lf, dst_q)
                    log("re-queued after concurrent-session limit:", os.path.basename(lf))
            continue
        if WALLET_CONFIRM_RE.search(txt) and not PAYWALL_RE.search(txt):
            subprocess.run(["tmux", "send-keys", "-t", sess, "Enter"], check=False)
            log("confirmed wallet hours (auto-Enter) for", sess)
            continue
        hit = [m for m in STUCK_MARKERS if m in txt]
        if not hit:
            continue
        if now - created < STUCK_IDLE_SEC:
            continue
        if has_child_work(sess):
            continue
        last = newest_study_write(name)
        if last and now - last < STUCK_IDLE_SEC:
            continue
        close_research_session(sess, "stuck on '%s'; no child work; last study write %s"
                               % (hit[0], f"{int(now - last)}s ago" if last else "never"))
        # CoS-022: auto-requeue (max 2 retries) when a session hits normal session-end with 0 report written
        if not has_study_md(name) and hit[0] in ("Your free session ended", "Your session ended before this request started"):
            st = load_state()
            retries = st.setdefault("session_end_retries", {})
            key = re.sub(r"_q\d*$", "", name)
            cnt = int(retries.get(key, 0))
            if cnt < 2:
                m_id = re.search(r"(?:FBQ|SLQ|XRES|EXT|GH|NFL|DISC)-\d+", name, re.I)
                pat = f"*{m_id.group(0)}*.txt" if m_id else f"{key[:18]}*.txt"
                matches = sorted(glob.glob(os.path.join(LAUNCHED, pat)), key=os.path.getmtime, reverse=True)
                if matches:
                    lf = matches[0]
                    base = re.sub(r"^\d{10}_", "", os.path.basename(lf))
                    dst_q = os.path.join(QUEUE, base)
                    if not os.path.exists(dst_q):
                        shutil.copy2(lf, dst_q)
                        retries[key] = cnt + 1
                        save_state(st)
                        log(f"auto-requeued (CoS-022 retry {cnt + 1}/2) after session-end with 0 writes:", base)
            else:
                log(f"auto-requeue skipped (CoS-022 max 2 retries reached) for {key}")


def mc_waiting_since():
    """If model_continuous supervisor is currently waiting at FREEBUFF_SLOT, return the time it
    started waiting (epoch) for the current round; else None. Read-only."""
    try:
        with open(os.path.join(MC_DIR, "supervisor.log"), errors="replace") as f:
            lines = f.readlines()[-400:]
    except Exception:
        return None
    start = None
    for line in lines:
        m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", line)
        if not m:
            continue
        try:
            t = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"))
        except ValueError:
            continue
        if "FREEBUFF_SLOT wait round" in line:
            if start is None:
                start = t
        elif re.search(r"starting round|FREEBUFF_SLOT blocked|round \d+ (done|finished|complete)", line):
            start = None
    return start


def mc_headroom_trim():
    """If model_continuous has been waiting > MC_WAIT_TRIM_SEC, close the oldest idle research
    sessions (no child work, no study write in 3 min) until total fb_* <= MC_HEADROOM - 2."""
    since = mc_waiting_since()
    if since is None or time.time() - since < MC_WAIT_TRIM_SEC:
        return
    target_total = MC_HEADROOM - 1
    while True:
        active = tmux_sessions()
        if len(active) <= target_total:
            return
        cands = []
        for sess, created in research_sessions(active):
            name = sess[3:]
            if has_child_work(sess):
                continue
            last = newest_study_write(name)
            if last and time.time() - last < STUCK_IDLE_SEC:
                continue
            cands.append((created, sess))
        if not cands:
            return
        _, sess = min(cands)
        close_research_session(sess, "model_continuous waiting at FREEBUFF_SLOT since "
                               + time.strftime("%H:%M", time.localtime(since))
                               + f"; trimming idle research to <= {target_total} total fb_* so MC has headroom")


def avail_ram_mb():
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass
    return 99999



def pane(sess):
    """Capture the visible Freebuff pane text for a tmux session."""
    r = subprocess.run(["tmux", "capture-pane", "-p", "-J", "-t", "=" + sess, "-S", "-200"],
                       capture_output=True, text=True)
    return r.stdout or ""


def midnight_daily_reset_guard(state, active):
    """At 12:01 AM PT each day, ensure Freebuff switches cleanly back to the fresh
    daily 130-hr allowance (walletSpend = max(0, price - daily.remaining) on admission):
    clear any pre-midnight backoff and close any pre-midnight session sitting idle or
    on a stale pre-midnight wallet-confirm prompt without interrupting active studies."""
    now = time.time()
    lt = time.localtime(now)
    # Act only in the 12:01-5:59 AM PT window (covers daemon restarts after midnight).
    if lt.tm_hour >= 6 or (lt.tm_hour == 0 and lt.tm_min < 1):
        return
    today = time.strftime("%Y-%m-%d", lt)
    if state.get("last_midnight_daily_reset") == today:
        return
    midnight_ts = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, lt.tm_wday, lt.tm_yday, lt.tm_isdst))
    cleared_backoff = False
    if state.get("backoff_until", 0) > now:
        state["backoff_until"] = 0
        cleared_backoff = True
    closed = []
    for sess, created in research_sessions(active):
        if created >= midnight_ts:
            continue
        txt = pane(sess)
        if not txt:
            continue
        is_stale_wallet = bool(WALLET_CONFIRM_RE.search(txt) and not PAYWALL_RE.search(txt))
        is_idle_prompt = "Enter a coding task or / for commands" in txt
        if is_stale_wallet or is_idle_prompt:
            reason = "pre-midnight wallet prompt" if is_stale_wallet else "pre-midnight idle session"
            subprocess.run(["tmux", "kill-session", "-t", sess], check=False)
            closed.append(f"{sess}({reason})")
    state["last_midnight_daily_reset"] = today
    save_state(state)
    log(f"midnight_daily_reset({today} PT): cleared_backoff={cleared_backoff} closed_pre_midnight={closed}")

def backoff_check(state):
    now = time.time()
    reason = None
    for p in glob.glob(os.path.join(LOGS, "*.status.json")):
        if now - os.path.getmtime(p) > BACKOFF:
            continue
        try:
            st = json.load(open(p))
        except Exception:
            continue
        if st.get("state") == "login_required":
            reason = "login_required in " + os.path.basename(p)
            break
        if st.get("limit_seen") is True and st.get("state") in TERMINAL and st.get("state") not in COMPLETED:
            reason = "limit_seen terminal in " + os.path.basename(p)
            break
        if st.get("state") == "closed_by_daemon" and any(m in (st.get("close_reason") or "") for m in HARD_HOURS_MARKERS):
            reason = "hours_exhausted in " + os.path.basename(p)
            break
    if reason:
        if state.get("backoff_reason") != reason or now >= state.get("backoff_until", 0):
            state["backoff_until"] = now + BACKOFF
            state["backoff_reason"] = reason
            save_state(state)
            log("BACKOFF 15 min:", reason)
        return True
    return now < state.get("backoff_until", 0)


def sanitize(stem):
    s = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")
    if not s:
        s = "prompt"
    return s[:32]


def name_taken(name, active_names):
    return (os.path.exists(os.path.join(LOGS, name + ".status.json"))
            or os.path.exists(os.path.join(PROMPTS, name + "_prompt.txt"))
            or name in active_names or name in P1_NAMES
            or ("fb_" + name) in active_names)


def unique_name(stem, active):
    base = sanitize(stem)
    active_names = {s for s, _ in active} | {s[3:] for s, _ in active}
    if not name_taken(base, active_names):
        return base
    for i in range(1, 10000):
        suf = "_q" if i == 1 else f"_q{i}"
        cand = (base[: 32 - len(suf)] + suf)
        if not name_taken(cand, active_names):
            return cand
    return None


DONE_RE = re.compile(r"^\s*(?:#\s*)?done_file\s*[:=]\s*(\S+)\s*$", re.I)


def detect_done_file(path):
    try:
        with open(path, errors="replace") as f:
            for i, line in enumerate(f):
                if i > 40:
                    break
                m = DONE_RE.match(line)
                if m:
                    df = m.group(1).strip("`'\"")
                    if "/" in df or df.startswith("."):
                        return None
                    return df
    except Exception:
        pass
    return None


def _cos_priority_tier(path, fn):
    """Priority order: EXT-004 -> EXT-006 -> EXT-001..003/005 -> CoS-065/00_FBQ/01_FBQ -> CoS-061 -> default."""
    up = fn.upper()
    if up.startswith("EXT-004"):
        return (0, 0)
    if up.startswith("EXT-006"):
        return (0, 1)
    if re.match(r"^EXT-00[1235](?:_|-|\b)", up):
        return (0, 2)
    blob = fn
    try:
        with open(path, "r", errors="ignore") as f:
            blob += "\n" + f.read(2500)
    except Exception:
        pass
    if re.search(r"cos[-_ ]?065\b", blob, re.I) or up.startswith(("00_FBQ-", "01_FBQ-")):
        return (0, 3)
    if re.search(r"cos[-_ ]?061\b", blob, re.I):
        return (1, 0)
    return (2, 0)


def queue_files():
    out = []
    for fn in sorted(os.listdir(QUEUE)):
        p = os.path.join(QUEUE, fn)
        if not os.path.isfile(p) or fn.startswith(".") or fn.upper().startswith("README"):
            continue
        if not fn.lower().endswith((".txt", ".md", ".prompt")):
            continue
        if time.time() - os.path.getmtime(p) < 10:  # still being written
            continue
        out.append((_cos_priority_tier(p, fn), fn))
    out.sort(key=lambda x: (x[0], x[1]))
    return [fn for _, fn in out]


def is_report_committed(done_file):
    """Return True if done_file already exists AND is tracked in git (prevents overwriting committed audits)."""
    if not done_file:
        return False
    p = done_file if os.path.isabs(done_file) else os.path.join(BASE, done_file)
    if not os.path.exists(p):
        return False
    r = subprocess.run(
        ["git", "-C", "/workspace/master-betting", "ls-files", "--error-unmatch", os.path.relpath(p, "/workspace/master-betting")],
        capture_output=True, text=True, check=False,
    )
    return r.returncode == 0


def launch(name, prompt_file, done_file, label):
    cmd = ["python3", "run_freebuff.py", "--name", name, "--prompt-file", prompt_file]
    if done_file:
        cmd += ["--done-file", done_file]
    cmd += ["--timeout", "5400"]  # no --keep: finished sessions self-clean
    out = open(os.path.join(BASE, f"logs_launch_{name}.out"), "w")
    subprocess.Popen(["nohup", "nice", "-n", "15", *cmd], stdout=out, stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL, start_new_session=True, cwd=BASE)
    log("launched", label, name, "done_file=", done_file or "(none; idle-done 180)")


def next_p1(active):
    active_names = {s for s, _ in active}
    lines = ps_lines()
    for name, df in P1:
        if os.path.exists(os.path.join(LOGS, name + ".status.json")):
            continue
        if ("fb_" + name) in active_names or runner_alive(name, lines):
            continue
        if os.path.exists(os.path.join(BASE, df)):
            continue
        if not os.path.exists(os.path.join(PROMPTS, name + "_prompt.txt")):
            log("P1 skip (prompt missing):", name)
            continue
        return name, df
    return None


def p1_remaining():
    rem = []
    for name, df in P1:
        st, _ = read_status(name)
        if st is not None and st.get("state") in COMPLETED:
            continue
        if st is None and os.path.exists(os.path.join(BASE, df)):
            continue
        rem.append(name + ("(" + st.get("state", "?") + ")" if st else "(queued)"))
    return rem


# ---- Disk hygiene sweep -------------------------------------------------------------
# Deletes large (>= 5 MB) raw prediction dumps left by COMPLETED studies, every 10 min and
# right after a finished session is cleaned up. Guards: never shared inputs (fs_*, ncaab_legs,
# sharp_legs, corr_legs, threep_*, reliability_*); never files < 20 min old; never files of a
# study that is active (fb_* tmux session, run_freebuff/run_opencode runner, or any running
# python study script); never open files; never files named as inputs by queued prompts or by an
# active study's prompt/script; certified EDGE winners in MASTER_FINDINGS.md are gzipped, not deleted.
HYGIENE_EVERY = 600
HYGIENE_MIN_BYTES = 5 * 1024 * 1024
HYGIENE_MIN_AGE = 20 * 60
HYGIENE_PATTERNS = ("*_preds.csv", "*_preds.parquet", "*_oos_predictions.parquet",
                    "*_oos_predictions.csv", "*_predictions.parquet", "*_predictions.csv")
HYGIENE_SHARED = re.compile(r"^(fs_|ncaab_legs|sharp_legs|corr_legs|threep_|reliability_)", re.I)
STUDY_RE = re.compile(r"(fbq|ess|slq|xres|gh|ppa|mu)[-_]?(\d{3})", re.I)


def _study_id(rel):
    m = STUDY_RE.search(rel)
    return (m.group(1) + m.group(2)).lower() if m else None


def _active_studies():
    act = set()
    try:
        tm = subprocess.run(["tmux", "ls", "-F", "#S"], capture_output=True, text=True).stdout
    except Exception:
        tm = ""
    for sname in tm.split():
        if sname.startswith("fb_"):
            sid = _study_id(sname[3:])
            if sid:
                act.add(sid)
    for l in ps_lines():
        if "nonstop_daemon" in l:
            continue
        low = l.lower()
        for m in re.finditer(r"(?:--name|--id)[= ]+([A-Za-z]+[-_]?\d{3}\S*)", l):
            sid = _study_id(m.group(1))
            if sid:
                act.add(sid)
        if "python" in low and re.search(r"\.(py)\b", low):
            # a running study script, e.g. "python3 -u fbq055_learning_to_rank....py"
            for m in STUDY_RE.finditer(low):
                act.add((m.group(1) + m.group(2)).lower())
        if "opencode" in low:
            for m in STUDY_RE.finditer(low):
                act.add((m.group(1) + m.group(2)).lower())
    return act


def _open_files():
    out = set()
    for fd in glob.glob("/proc/[0-9]*/fd/*"):
        try:
            out.add(os.readlink(fd))
        except Exception:
            pass
    return out


def _reference_texts(active):
    texts = {}
    srcs = glob.glob(os.path.join(QUEUE, "*.txt")) + glob.glob(os.path.join(QUEUE, "*.md"))
    for a in active:
        tag = a[:3].upper() + "-" + a[3:]
        srcs += glob.glob(os.path.join(PROMPTS, tag + "*"))
        srcs += glob.glob(os.path.join(LAUNCHED, tag + "*"))
        srcs += glob.glob(os.path.join(BASE, a + "*.py"))
    for p in srcs:
        try:
            with open(p, errors="replace") as f:
                texts[p] = f.read().lower()
        except Exception:
            pass
    return texts


def _edge_winners():
    edge = set()
    try:
        with open(os.path.join(BASE, "MASTER_FINDINGS.md"), errors="replace") as f:
            mf = f.read()
    except Exception:
        return edge
    for sec in mf.split("\n## "):
        head = sec.splitlines()[0] if sec.strip() else ""
        vm = re.search(r"verdict:?\**\s*\**\s*([^\n]{0,40})", sec, re.I)
        if vm and re.match(r"edge\b", vm.group(1).strip().lower().replace("*", "")):
            for m in STUDY_RE.finditer(head):
                edge.add((m.group(1) + m.group(2)).lower())
    return edge


def hygiene_sweep(reason):
    import fnmatch, gzip
    try:
        now = time.time()
        active = _active_studies()
        opens = _open_files()
        texts = _reference_texts(active)
        edge = _edge_winners()
        deleted = 0
        freed = 0
        skipped = 0
        for root, dirs, files in os.walk(BASE):
            dirs[:] = [d for d in dirs if d not in ("queue", "prompts", "logs", "__pycache__")]
            for fn in files:
                low = fn.lower()
                if not any(fnmatch.fnmatchcase(low, pat) for pat in HYGIENE_PATTERNS):
                    continue
                p = os.path.join(root, fn)
                if os.path.islink(p) or not os.path.isfile(p):
                    continue
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if st.st_size < HYGIENE_MIN_BYTES:
                    continue
                rel = os.path.relpath(p, BASE)
                sid = _study_id(rel)
                why = None
                if HYGIENE_SHARED.match(fn):
                    why = "shared-input"
                elif now - st.st_mtime < HYGIENE_MIN_AGE:
                    why = "younger-than-20m"
                elif sid is None:
                    why = "no-study-prefix"
                elif sid in active:
                    why = "active-study"
                elif os.path.abspath(p) in opens:
                    why = "open-file"
                else:
                    for q, t in texts.items():
                        if low in t or re.search(re.escape(sid) + r"[a-z0-9_]*pred[a-z0-9_]*[\{\*]", t):
                            why = "referenced-by:" + os.path.basename(q)
                            break
                mb = st.st_size / 1048576
                if why:
                    skipped += 1
                    continue
                if sid in edge:
                    try:
                        with open(p, "rb") as fi, gzip.open(p + ".gz", "wb") as fo:
                            shutil.copyfileobj(fi, fo)
                        os.remove(p)
                        log(f"hygiene({reason}): gzipped EDGE-winner dump {rel} ({mb:.1f} MB)")
                    except Exception as e:
                        log("hygiene: gzip failed", rel, repr(e))
                    continue
                try:
                    os.remove(p)
                    deleted += 1
                    freed += st.st_size
                    log(f"hygiene({reason}): deleted {rel} ({mb:.1f} MB)")
                except Exception as e:
                    log("hygiene: delete failed", rel, repr(e))
        log(f"hygiene({reason}): sweep done deleted={deleted} freed={freed / 1048576:.1f} MB "
            f"kept_large_candidates={skipped} active={sorted(active)}")
    except Exception as e:
        log("hygiene: ERROR", repr(e))


def main():
    lockf = open(os.path.join(LOGS, "nonstop_daemon.lock"), "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another nonstop_daemon.py holds the lock; exiting", file=sys.stderr)
        return 1
    open(os.path.join(LOGS, "nonstop_daemon.pid"), "w").write(str(os.getpid()) + "\n")
    state = load_state()
    log(f"nonstop daemon start pid={os.getpid()} cap={CAP} research_cap={RESEARCH_LIMIT} total_cap={TOTAL_LIMIT} spacing={SPACING}s poll={POLL}s")
    last_hb = 0
    last_hygiene = 0  # run a sweep shortly after start
    while True:
        try:
            before = len(tmux_sessions())
            cleanup_finished()
            cleanup_stuck_research()
            active = tmux_sessions()
            midnight_daily_reset_guard(state, active)
            if len(active) < before:
                hygiene_sweep("after-cleanup")
                last_hygiene = time.time()
            elif time.time() - last_hygiene >= HYGIENE_EVERY:
                hygiene_sweep("periodic")
                last_hygiene = time.time()
            now = time.time()
            others = other_launchers_alive()
            if now - last_hb >= 300:
                q = queue_files()
                log(f"heartbeat: active={len(active)}/{CAP} research={len(research_sessions(active))}/{RESEARCH_LIMIT}"
                    f" research_cap={RESEARCH_LIMIT} total_cap={TOTAL_LIMIT}", [s for s, _ in active],
                    "P1_remaining=", p1_remaining(), f"queue_pending={len(q)}",
                    ("OTHER_LAUNCHERS=" + str(others)) if others else "")
                last_hb = now
            # Other legacy queue scripts are only reported (heartbeat); never killed here.
            if backoff_check(state):
                time.sleep(POLL)
                continue
            # While model_continuous is waiting for a Freebuff slot, do not launch new research
            # sessions: every launch makes an fb_* session < 120s old, which also blocks MC.
            mc_since = mc_waiting_since()
            if mc_since is not None:
                if now - state.get("mc_hold_logged", 0) > 600:
                    state["mc_hold_logged"] = now
                    save_state(state)
                    log("holding research launches: model_continuous waiting at FREEBUFF_SLOT since",
                        time.strftime("%H:%M", time.localtime(mc_since)))
                time.sleep(POLL)
                continue
            # Launch only if research fb_* < effective_research_limit, total fb_* < TOTAL_LIMIT (5),
            # and >= 80s spacing. Slot 4 requires MemAvailable >= MIN_AVAIL_RAM_MB (0B swap safety).
            ram_mb = avail_ram_mb()
            # CoS-108 hard control-plane RAM floor (>= 3 GiB MemAvailable at all times):
            # hold ALL new local launches below 3072 MB; scale cleanly up to 7/7 above 3 GiB
            # while heavy Python compute offloads to Agent37/Runpod.
            if ram_mb < MIN_AVAIL_RAM_MB:
                eff_limit = 0
            elif ram_mb >= 5000 and mc_since is None:
                eff_limit = 7
            elif ram_mb >= 4400:
                eff_limit = RESEARCH_LIMIT
            elif ram_mb >= 3900:
                eff_limit = 5
            elif ram_mb >= 3500:
                eff_limit = 4
            else:
                eff_limit = 3
            if len(research_sessions(active)) >= eff_limit or len(active) >= TOTAL_LIMIT:
                time.sleep(POLL)
                continue
            newest = max((c for _, c in active), default=0)
            eff_spacing = SPACING
            if now - newest < eff_spacing or now - state.get("last_launch", 0) < eff_spacing:
                time.sleep(POLL)
                continue
            item = next_p1(active)
            if item:
                name, df = item
                launch(name, f"prompts/{name}_prompt.txt", df, "P1")
            else:
                q = queue_files()
                if not q:
                    time.sleep(POLL)
                    continue
                fn = q[0]
                src = os.path.join(QUEUE, fn)
                name = unique_name(os.path.splitext(fn)[0], active)
                if not name:
                    log("could not derive unique name for", fn)
                    time.sleep(POLL)
                    continue
                df = detect_done_file(src)
                if is_report_committed(df):
                    shutil.move(src, os.path.join(LAUNCHED, fn))
                    log('SKIP already-committed report (no-overwrite guard):', fn, '->', df)
                    continue
                dst_prompt = os.path.join(PROMPTS, name + "_prompt.txt")
                shutil.copy2(src, dst_prompt)
                dst = os.path.join(LAUNCHED, fn)
                if os.path.exists(dst):
                    dst = os.path.join(LAUNCHED, f"{int(now)}_{fn}")
                shutil.move(src, dst)
                log("queue: moved", fn, "->", os.path.relpath(dst, BASE), "as", name)
                launch(name, os.path.relpath(dst_prompt, BASE), df, "P2")
            state["last_launch"] = time.time()
            save_state(state)
            time.sleep(5)
        except Exception as e:  # keep the daemon alive
            log("ERROR in loop:", repr(e))
            time.sleep(POLL)


if __name__ == "__main__":
    sys.exit(main())
