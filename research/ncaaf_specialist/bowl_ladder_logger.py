#!/usr/bin/env python3
"""Forward-only logger of Kalshi NCAAF bowl/CFP ladders (NCAAF Specialist, Dec 8 2026).

Read-only: uses Kalshi's PUBLIC market-data endpoint (GET /trade-api/v2/markets). No auth, no orders.
Each pass logs every OPEN market in KXNCAAFGAME, KXNCAAFSPREAD, KXNCAAFTOTAL, KXNCAAFTEAMTOTAL.

Output: ladder_log/ladders_YYYY-MM-DD.csv.gz (one file per PT day, ONE gzip stream). Each pass rewrites
the day file (old content + new pass) to a temp file and atomically renames it, so `zcat`, `gzip -t`,
`gzip -dc` and Python gzip read it cleanly and a crash can never leave a half-written file.
Size: ~5 KB for the first 3 passes; projected a few MB through Jan 20 2027 (hard cap 45 MB on data files).
Pass block format:
    #pass,<ts_utc ISO>,<ts_pt ISO>,n=<rows>,game=<n>,spread=<n>,total=<n>,teamtotal=<n>,px=cents
    ticker,strike,yes_bid_cents,yes_ask_cents,last_cents,volume,open_interest
    ...
Prices are integer cents (Kalshi quotes whole cents). Strike is blank for winner markets.

Modes:
    loop        poll every 45 min until STOP_AT (Jan 21 2027 00:00 PT). Only runs as the supervisor's child.
    once        one pass, then exit (manual test; refused if it would duplicate within 10 min)
    supervise   wrapper loop: holds the pidfile lock, runs `loop`, restarts it after a crash
    stop        ask the supervisor (and its child) to stop via SIGTERM
    status      show pidfile / lock / output sizes

Single-copy guard: ladder_log/logger.pid is opened and flock()ed by the supervisor for its whole life.
The kernel releases the lock if the supervisor dies, so a stale pidfile never blocks a restart, and a
second supervisor started while one is alive exits with code 3.
"""
import datetime as dt
import fcntl
import gzip
import json
import os
import random
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(HERE, "ladder_log")
PIDFILE = os.path.join(LOG_DIR, "logger.pid")
RUNLOG = os.path.join(LOG_DIR, "logger.log")
STOPFLAG = os.path.join(LOG_DIR, "STOP")

API = "https://api.elections.kalshi.com/trade-api/v2/markets"
SERIES = [  # (label, series_ticker)
    ("game", "KXNCAAFGAME"),
    ("spread", "KXNCAAFSPREAD"),
    ("total", "KXNCAAFTOTAL"),
    ("teamtotal", "KXNCAAFTEAMTOTAL"),
]
PT = ZoneInfo("America/Los_Angeles")
UTC = dt.timezone.utc
INTERVAL_S = 45 * 60
STOP_AT = dt.datetime(2027, 1, 21, 0, 0, tzinfo=PT)  # "stop on its own after Jan 20 2027"
SIZE_CAP_BYTES = 45 * 1024 * 1024  # hard cap on ladder_log/ data; target well under 50 MB
RUNLOG_MAX = 256 * 1024
DEDUPE_S = 600  # skip a pass if one was logged < 10 min ago (restart duplicates)
UA = "ncaaf-bowl-ladder-logger/1.0 (read-only research)"
REQ_TIMEOUT = 30
MAX_TRIES = 6

_stop = False


def now_utc():
    return dt.datetime.now(UTC)


def log(msg):
    line = f"{dt.datetime.now(PT).strftime('%Y-%m-%d %H:%M:%S PT')} {msg}\n"
    try:
        if os.path.exists(RUNLOG) and os.path.getsize(RUNLOG) > RUNLOG_MAX:
            with open(RUNLOG, "rb") as f:
                f.seek(-RUNLOG_MAX // 2, os.SEEK_END)
                tail = f.read()
            with open(RUNLOG, "wb") as f:
                f.write(b"[truncated]\n" + tail)
        with open(RUNLOG, "a") as f:
            f.write(line)
    except OSError:
        pass


def _on_term(signum, frame):
    global _stop
    _stop = True


def stopping():
    return _stop or os.path.exists(STOPFLAG)


def interruptible_sleep(seconds):
    end = time.monotonic() + seconds
    while not stopping() and time.monotonic() < end:
        time.sleep(min(5.0, max(0.0, end - time.monotonic())))


# ---------------------------------------------------------------- fetching
def fetch_json(url):
    delay = 5.0
    last_err = None
    for attempt in range(1, MAX_TRIES + 1):
        if stopping():
            raise RuntimeError("stopping")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=REQ_TIMEOUT) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code == 429 or 500 <= e.code < 600:
                ra = e.headers.get("Retry-After") if e.headers else None
                wait = float(ra) if ra and ra.replace(".", "", 1).isdigit() else delay
            else:
                raise RuntimeError(last_err)
        except Exception as e:  # network errors, timeouts, bad JSON
            last_err = f"{type(e).__name__}: {e}"
            wait = delay
        wait = min(wait, 300.0) + random.uniform(0, 2)
        log(f"fetch retry {attempt}/{MAX_TRIES} after {last_err}; sleep {wait:.0f}s")
        interruptible_sleep(wait)
        delay *= 2
    raise RuntimeError(f"gave up after {MAX_TRIES} tries: {last_err}")


def fetch_series(series):
    out, cursor = [], ""
    for _ in range(50):
        q = {"series_ticker": series, "status": "open", "limit": 1000}
        if cursor:
            q["cursor"] = cursor
        d = fetch_json(API + "?" + urllib.parse.urlencode(q))
        out.extend(d.get("markets") or [])
        cursor = d.get("cursor") or ""
        if not cursor:
            break
    return out


def cents(x):
    if x in (None, ""):
        return ""
    try:
        return str(int(round(float(x) * 100)))
    except (TypeError, ValueError):
        return ""


def num(x):
    if x in (None, ""):
        return ""
    s = str(x)
    return s[:-3] if s.endswith(".00") else s


# ---------------------------------------------------------------- writing
def dir_bytes():
    total = 0
    for name in os.listdir(LOG_DIR):
        p = os.path.join(LOG_DIR, name)
        if os.path.isfile(p) and (name.endswith(".csv.gz") or name.endswith(".csv")):
            total += os.path.getsize(p)
    return total


def build_block(ts):
    counts, rows = {}, []
    for label, series in SERIES:
        ms = fetch_series(series)
        counts[label] = len(ms)
        for m in ms:
            strike = m.get("floor_strike")
            rows.append(",".join([
                m.get("ticker", ""),
                "" if strike is None else str(strike),
                cents(m.get("yes_bid_dollars")),
                cents(m.get("yes_ask_dollars")),
                cents(m.get("last_price_dollars")),
                num(m.get("volume_fp")),
                num(m.get("open_interest_fp")),
            ]))
    rows.sort()
    hdr = "#pass,{},{},n={},{},px=cents".format(
        ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        ts.astimezone(PT).isoformat(timespec="seconds"),
        len(rows),
        ",".join(f"{k}={v}" for k, v in counts.items()),
    )
    return hdr + "\n" + "\n".join(rows) + "\n", len(rows), counts


def append_block(ts, block):
    """Rewrite the PT-day file as ONE gzip stream (old content + new pass) via temp file + atomic rename.
    A single stream compresses ~6x better than concatenated members; rename means readers never see a partial file."""
    day = ts.astimezone(PT).strftime("%Y-%m-%d")
    path = os.path.join(LOG_DIR, f"ladders_{day}.csv.gz")
    old = b""
    if os.path.exists(path):
        with gzip.open(path, "rb") as f:
            old = f.read()
    data = old + block.encode("utf-8")
    tmp = path + ".tmp"
    with open(tmp, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=raw, mtime=0) as gz:
            gz.write(data)
        raw.flush()
        os.fsync(raw.fileno())
    os.replace(tmp, path)
    return path


def last_pass_age_s():
    """Age of newest pass, from newest daily file's last #pass header."""
    files = sorted(n for n in os.listdir(LOG_DIR) if n.startswith("ladders_") and n.endswith(".csv.gz"))
    if not files:
        return None
    try:
        with gzip.open(os.path.join(LOG_DIR, files[-1]), "rt") as f:
            last = None
            for line in f:
                if line.startswith("#pass,"):
                    last = line.split(",")[1]
        if not last:
            return None
        t = dt.datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        return (now_utc() - t).total_seconds()
    except Exception:
        return None


def one_pass():
    ts = now_utc()
    age = last_pass_age_s()
    if age is not None and 0 <= age < DEDUPE_S:
        log(f"pass skipped: previous pass {age:.0f}s ago (< {DEDUPE_S}s dedupe window)")
        return "skipped"
    block, n, counts = build_block(ts)
    if dir_bytes() + len(block) > SIZE_CAP_BYTES:
        log(f"SIZE CAP reached ({dir_bytes()} bytes >= {SIZE_CAP_BYTES}); pass NOT written")
        return None
    path = append_block(ts, block)
    log(f"pass ok rows={n} " + " ".join(f"{k}={v}" for k, v in counts.items())
        + f" -> {os.path.basename(path)} file={os.path.getsize(path)}B dir_data={dir_bytes()}B")
    return n, counts, path


# ---------------------------------------------------------------- modes
LOCK_FD_ENV = "BOWL_LADDER_LOCK_FD"


def holds_pidfile_lock(fd):
    """True if fd is open on the pidfile inode and a LOCK_EX attempt on a NEW open of it is refused."""
    try:
        st_fd = os.fstat(fd)
        st_p = os.stat(PIDFILE)
    except OSError:
        return False
    if (st_fd.st_ino, st_fd.st_dev) != (st_p.st_ino, st_p.st_dev):
        return False
    return pidfile_locked()


def pidfile_locked():
    """True if some live process holds the pidfile flock."""
    try:
        fd = os.open(PIDFILE, os.O_RDWR | os.O_CREAT, 0o644)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


def read_pid():
    try:
        with open(PIDFILE) as f:
            return int(f.read().split()[0])
    except Exception:
        return None


def mode_loop():
    signal.signal(signal.SIGTERM, _on_term)
    signal.signal(signal.SIGINT, _on_term)
    # Only the supervisor's own child may run the loop: it inherits the supervisor's locked pidfile fd.
    try:
        lock_fd = int(os.environ.get(LOCK_FD_ENV, "-1"))
    except ValueError:
        lock_fd = -1
    if lock_fd < 0 or not holds_pidfile_lock(lock_fd):
        log(f"loop refused pid={os.getpid()}: not started by the pidfile-holding supervisor")
        print("refused: the loop only runs as a child of `supervise` (pidfile guard)", file=sys.stderr)
        return 3
    supervisor_pid = os.getppid()
    log(f"loop start pid={os.getpid()} supervisor={supervisor_pid} interval={INTERVAL_S}s stop_at={STOP_AT.isoformat()}")
    fails = 0
    while not stopping():
        if os.getppid() != supervisor_pid:  # supervisor died -> exit so a fresh supervisor can take over
            log("loop: supervisor is gone; exiting")
            return 0
        if now_utc() >= STOP_AT:
            log("reached stop date (after Jan 20 2027 PT); exiting")
            return 0
        t0 = time.monotonic()
        try:
            one_pass()
            fails = 0
            age = last_pass_age_s()  # align to 45 min after the last LOGGED pass (restart-safe cadence)
            sleep_s = INTERVAL_S - age if age is not None and 0 <= age < INTERVAL_S else INTERVAL_S - (time.monotonic() - t0)
        except Exception as e:
            fails += 1
            sleep_s = min(INTERVAL_S, 60 * (2 ** (fails - 1)))  # 1,2,4,8,16,32,45 min
            log(f"pass FAILED ({type(e).__name__}: {e}); consecutive={fails}; retry in {sleep_s:.0f}s")
        end = time.monotonic() + max(30.0, sleep_s)
        while not stopping() and time.monotonic() < end and os.getppid() == supervisor_pid:
            time.sleep(min(5.0, max(0.0, end - time.monotonic())))
    log("loop stopping (signal, STOP flag, or supervisor gone)")
    return 0


def mode_once():
    age = last_pass_age_s()
    if age is not None and age < 600 and "--force" not in sys.argv:
        print(f"refused: last pass was {age:.0f}s ago (use --force to log anyway)", file=sys.stderr)
        return 3
    r = one_pass()
    print("pass result:", r)
    return 0 if r else 1


def mode_supervise():
    os.makedirs(LOG_DIR, exist_ok=True)
    fd = os.open(PIDFILE, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"refused: another supervisor holds {PIDFILE} (pid {read_pid()})", file=sys.stderr)
        return 3
    os.ftruncate(fd, 0)
    os.lseek(fd, 0, os.SEEK_SET)
    os.write(fd, f"{os.getpid()}\n".encode())
    os.fsync(fd)
    if os.path.exists(STOPFLAG):
        os.remove(STOPFLAG)
    signal.signal(signal.SIGTERM, _on_term)
    signal.signal(signal.SIGINT, _on_term)
    log(f"supervisor start pid={os.getpid()} nice={os.nice(0)}")
    child = None
    crashes = 0
    try:
        while not stopping():
            if now_utc() >= STOP_AT:
                log("supervisor: reached stop date; exiting")
                break
            started = time.monotonic()
            env = dict(os.environ, **{LOCK_FD_ENV: str(fd)})
            child = subprocess.Popen([sys.executable, os.path.abspath(__file__), "loop"],
                                     pass_fds=(fd,), env=env)
            while child.poll() is None:
                if stopping():
                    child.terminate()
                    try:
                        child.wait(20)
                    except subprocess.TimeoutExpired:
                        child.kill()
                    break
                time.sleep(2)
            rc = child.returncode
            child = None
            if stopping() or rc in (0, 3):
                log(f"supervisor: loop exited rc={rc}; not restarting")
                break
            crashes = 1 if time.monotonic() - started > 3600 else crashes + 1
            wait = min(900, 30 * (2 ** (crashes - 1)))
            log(f"supervisor: loop died rc={rc}; restart #{crashes} in {wait}s")
            interruptible_sleep(wait)
    finally:
        log("supervisor exit")
        try:
            os.ftruncate(fd, 0)
        except OSError:
            pass
        os.close(fd)  # releases flock
    return 0


def mode_stop():
    pid = read_pid()
    if not pid or not pidfile_locked():
        print("not running")
        return 1
    os.kill(pid, signal.SIGTERM)
    print(f"sent SIGTERM to supervisor pid {pid}")
    return 0


def mode_status():
    pid = read_pid()
    locked = pidfile_locked()
    print(f"pidfile={PIDFILE} pid={pid} lock_held={locked} stop_flag={os.path.exists(STOPFLAG)}")
    for n in sorted(os.listdir(LOG_DIR)):
        p = os.path.join(LOG_DIR, n)
        if os.path.isfile(p):
            print(f"  {n} {os.path.getsize(p)}B")
    print(f"data bytes={dir_bytes()} cap={SIZE_CAP_BYTES}")
    return 0


def main():
    os.makedirs(LOG_DIR, exist_ok=True)
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    return {"loop": mode_loop, "once": mode_once, "supervise": mode_supervise,
            "stop": mode_stop, "status": mode_status}.get(mode, mode_status)()


if __name__ == "__main__":
    sys.exit(main())
