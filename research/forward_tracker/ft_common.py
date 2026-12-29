"""Shared helpers for the forward tracker. Read-only Kalshi market data (public, unauthenticated GETs only; never orders)."""
import fcntl, json, os, re, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from research.live_snipe.preplacement_check import kalshi_taker_fee  # exact Kalshi taker fee (repo source of truth)

HERE = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'


def now_pt():
    return datetime.now(PT)


def J(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0'})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception:
            if i == tries - 1: raise
            time.sleep(1.5 * (i + 1))


def kalshi_markets(series=None, event=None, status='open'):
    """Public read-only market listing (GET). Pages through the cursor."""
    out, cur = [], ''
    while True:
        q = f'series_ticker={series}' if series else f'event_ticker={event}'
        if status: q += f'&status={status}'
        j = J(f'{KALSHI}/markets?{q}&limit=1000' + (f'&cursor={cur}' if cur else ''))
        ms = j.get('markets', []); out += ms; cur = j.get('cursor')
        if not cur or not ms: break
    return out


def fee(price):
    return kalshi_taker_fee(price, 1) if price and 0 < price < 1 else 0.0


def f2(x):
    try: return None if x in (None, '') else float(x)
    except (TypeError, ValueError): return None


def floor_tag(p):
    if p is None: return None
    return '80' if p >= 0.80 else ('75' if p >= 0.75 else '<75')


def norm_name(n):
    n = n.lower()
    for s in (' jr.', ' sr.', ' iii', ' iv', ' ii'): n = n.replace(s, '')
    return re.sub(r'[^a-z ]', '', n).strip()


def append_rows(path, rows, key=lambda r: (r['leg'], r['slot']), state=lambda r: (r.get('ask'), r.get('bid'), r.get('model_p'), r.get('cal_p'))):
    """Append-only write; never rewrites. Skips a row if its (leg, slot) key is already in the file, or if the leg's
    (ask, bid, model_p, cal_p) is unchanged since its last logged row (keeps the file small; runs.jsonl proves the leg was re-checked)."""
    path = Path(path); seen = set(); last = {}
    if path.exists():
        with open(path) as fh:
            for ln in fh:
                try: r = json.loads(ln); seen.add(key(r)); last[r['leg']] = state(r)
                except Exception: pass
    new = [r for r in rows if key(r) not in seen and last.get(r['leg']) != state(r)]
    uniq, k2 = [], set()
    for r in new:
        k = key(r)
        if k in k2: continue
        k2.add(k); uniq.append(r)
    # BUG-046 (Dec 15 restore left log.jsonl cut mid-line): if the file ends without a newline, start a new line first,
    # otherwise the first new row is glued onto the truncated tail and both become one unreadable line.
    # CoS-054: the write itself goes through append_jsonl_locked (flock + one os.write of newline-terminated rows).
    if append_jsonl_locked(path, uniq, always_open=True):
        print(f'append_rows: {path} ended mid-line (truncated tail); started a new line before appending', file=sys.stderr)
    return len(uniq), len(rows) - len(uniq)


def append_jsonl_locked(path, rows, always_open=False, lock_timeout=120.0):
    """CoS-054 (Bugs, Dec 23 2026): newline-safe, locked JSONL append.

    Why: the Dec 18 disk-full leftovers in log.jsonl / results.jsonl were rows cut mid-line; the BUG-046 guard then put the
    next append on a new line, leaving each fragment as its own unreadable line, and plain buffered 'a' writes from two
    processes can interleave. Here:
      - every row is serialized first (a row that cannot be serialized raises before anything is written);
      - an exclusive fcntl.flock is held for the tail check + write, so concurrent appenders cannot interleave;
      - if the file does not end with a newline, one is written first (BUG-046 / BUG-048 behaviour kept);
      - the whole batch (optional leading newline + rows, each ending in '\n') goes out with as few os.write calls as
        possible, then fsync;
      - if a write fails part-way (e.g. ENOSPC) or is short, the file is truncated back to its size before this append,
        so a failed append leaves no half row behind.
    Returns True if a leading newline was added because the file ended mid-line."""
    path = Path(path)
    lines = [json.dumps(r, separators=(',', ':')) for r in rows]
    for ln in lines:
        if '\n' in ln or '\r' in ln:
            raise ValueError('append_jsonl_locked: serialized row contains a raw newline')
    if not lines and not always_open and not path.exists():
        return False
    payload = ''.join(ln + '\n' for ln in lines).encode('utf-8')
    fd = os.open(str(path), os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o644)
    locked = False
    try:
        deadline = time.monotonic() + lock_timeout
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); locked = True; break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise TimeoutError(f'append_jsonl_locked: could not lock {path} within {lock_timeout}s; nothing written')
                time.sleep(0.05)
        size0 = os.fstat(fd).st_size
        lead = b''
        if size0 > 0:
            if os.pread(fd, 1, size0 - 1) != b'\n':
                lead = b'\n'
        if not payload and not lead:
            return False
        buf = memoryview(lead + payload)
        try:
            while buf:
                n = os.write(fd, buf)
                if n <= 0:
                    raise OSError(f'append_jsonl_locked: short write to {path}')
                buf = buf[n:]
            os.fsync(fd)
        except BaseException:
            try:
                os.ftruncate(fd, size0)
                os.fsync(fd)
            except OSError:
                pass
            raise
        return bool(lead)
    finally:
        if locked:
            try: fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError: pass
        os.close(fd)


def _ends_without_newline(path):
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0: return False
    with open(path, 'rb') as fh:
        fh.seek(-1, 2)
        return fh.read(1) != b'\n'


def read_jsonl(path):
    p = Path(path)
    if not p.exists(): return []
    out = []
    with open(p) as fh:
        for ln in fh:
            ln = ln.strip()
            if ln:
                try: out.append(json.loads(ln))
                except ValueError: pass
    return out
