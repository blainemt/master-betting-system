"""Shared helpers for the NBA paper forward logger (research/nba_specialist/forward_logger).

Paper only. Public, unauthenticated GETs only (ESPN site API, NBA.com static JSON, official NBA injury-report PDF,
RotoWire lineups page, Kalshi public trade-api market listings). Never places orders, never opens any *.db / sqlite file.

DB guard: importing this module installs a Python audit hook that (a) raises on any attempt to open a protected
database path (master.db, snapshots.db, odds_hist.db, pm.db, any *.db / *.db-wal / *.db-shm / *.sqlite* file) or to
call sqlite3.connect, and (b) refuses writes outside this folder (and /tmp for tests). AUDIT['db_touches'] stays 0
on a clean run and is written into every runs.jsonl row.
"""
import json, math, os, re, sys, time, unicodedata, urllib.request, subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]                      # /workspace/master-betting
PT = ZoneInfo('America/Los_Angeles')
ET = ZoneInfo('America/New_York')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'
ESPN = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba'
PRED_DIR = ROOT / 'data/predictions'
FORWARD_START = '2026-12-17'                # first date of the clean forward holdout

# ---------------------------------------------------------------- DB / write guard (audit hook)
PROTECTED_NAMES = {'master.db', 'snapshots.db', 'odds_hist.db', 'pm.db', 'forever2.sh'}
_DB_RE = re.compile(r'(\.db($|-wal$|-shm$|-journal$))|(\.sqlite\d?($|-))|box-store-snap', re.I)
AUDIT = {'db_touches': 0, 'blocked': [], 'opened_data_files': set()}
_WRITE_OK = [str(HERE), '/tmp']
_GUARD_ON = False


def _is_protected(path):
    p = str(path)
    return os.path.basename(p) in PROTECTED_NAMES or bool(_DB_RE.search(p))


def _hook(event, args):
    if event == 'sqlite3.connect' or event == 'sqlite3.connect/handle':
        AUDIT['db_touches'] += 1; AUDIT['blocked'].append(('sqlite3.connect', str(args[:1])))
        raise PermissionError('forward_logger DB guard: sqlite3.connect is forbidden')
    if event == 'open' and args and isinstance(args[0], (str, bytes, os.PathLike)):
        p = os.fsdecode(args[0]) if not isinstance(args[0], str) else args[0]
        if _is_protected(p):
            AUDIT['db_touches'] += 1; AUDIT['blocked'].append(('open', p))
            raise PermissionError(f'forward_logger DB guard: refusing to open protected path {p}')
        mode = args[1] if len(args) > 1 else 'r'
        flags = args[2] if len(args) > 2 else 0
        writing = (isinstance(mode, str) and any(c in mode for c in 'wax+')) or (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        ap = os.path.abspath(p)
        if writing and not any(ap.startswith(w) for w in _WRITE_OK) and not ap.startswith('/dev/') and '__pycache__' not in ap:
            AUDIT['blocked'].append(('write', ap))
            raise PermissionError(f'forward_logger write guard: refusing to write outside {HERE}: {ap}')
        if ap.startswith(str(ROOT / 'data')):
            AUDIT['opened_data_files'].add(os.path.relpath(ap, ROOT))


def install_guard():
    global _GUARD_ON
    if not _GUARD_ON:
        sys.dont_write_bytecode = True
        sys.addaudithook(_hook); _GUARD_ON = True


install_guard()


def audit_summary():
    files = sorted(AUDIT['opened_data_files'])
    return dict(db_touches=AUDIT['db_touches'], blocked=AUDIT['blocked'][:20], data_files_read=len(files),
                data_files_sample=files[:8])

# ---------------------------------------------------------------- time
def now_pt():
    return datetime.now(PT)


def iso(dt):
    return dt.astimezone(PT).isoformat(timespec='seconds') if dt else None


def parse_ts(s):
    if s is None: return None
    if isinstance(s, datetime): return s
    d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def slot5(dt):
    """5-minute capture bucket (PT) used as the idempotency key: reruns inside the same 5 minutes add nothing."""
    d = dt.astimezone(PT)
    return d.replace(minute=d.minute - d.minute % 5, second=0, microsecond=0).isoformat(timespec='minutes')


CHECKPOINTS = (90, 60, 30, 5)


def checkpoint_label(mtt):
    """Nearest target checkpoint for a game, or 'adhoc'. T-5 window is 0..15 min, others +-10 min."""
    if mtt is None: return 'adhoc'
    if 0 <= mtt <= 15: return 'T-5'
    for c in (30, 60, 90):
        if abs(mtt - c) <= 10: return f'T-{c}'
    if mtt < 0: return 'post_tip'
    return 'adhoc'


def dcode(d):
    return datetime.strptime(d, '%Y-%m-%d').strftime('%y%b%d').upper()

# ---------------------------------------------------------------- http
def http_get(url, accept='application/json', tries=3, timeout=30, referer=None):
    last = None
    for i in range(tries):
        try:
            h = {'Accept': accept, 'User-Agent': UA}
            if referer: h['Referer'] = referer
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (401, 403, 404): break
        except Exception as e:
            last = e
        time.sleep(1.5 * (i + 1))
    raise last


def http_json(url, **kw):
    return json.loads(http_get(url, **kw))

# ---------------------------------------------------------------- names / teams
def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', s)
    return re.sub(r'[^a-z]', '', s)


# canonical = ESPN abbreviations
CANON = {'GSW': 'GS', 'NYK': 'NY', 'SAS': 'SA', 'NOP': 'NO', 'NOR': 'NO', 'UTA': 'UTAH', 'WAS': 'WSH', 'PHO': 'PHX',
         'BRK': 'BKN', 'BKN': 'BKN', 'CHO': 'CHA', 'GS': 'GS', 'NY': 'NY', 'SA': 'SA', 'NO': 'NO', 'UTAH': 'UTAH', 'WSH': 'WSH'}
ALT = {'NY': ['NYK'], 'GS': ['GSW'], 'SA': ['SAS'], 'NO': ['NOP'], 'UTAH': ['UTA'], 'WSH': ['WAS'], 'PHX': ['PHO'], 'BKN': ['BRK']}


def canon(ab):
    ab = str(ab or '').upper().strip()
    return CANON.get(ab, ab)

# ---------------------------------------------------------------- jsonl
def read_jsonl(path):
    p = Path(path); out = []
    if not p.exists(): return out
    with open(p) as fh:
        for ln in fh:
            ln = ln.strip()
            if ln:
                try: out.append(json.loads(ln))
                except ValueError: pass
    return out


def append_unique(path, rows, key, ident=None, state=None):
    """Append-only, idempotent: rows whose key() already exists in the file are skipped. Never rewrites.
    If ident/state are given, a row is also skipped when state(row) equals the last logged state for ident(row)
    (unchanged since its previous capture; runs.jsonl proves it was re-checked then, so a forward-fill is exact)."""
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    old = read_jsonl(path)
    seen = {key(r) for r in old}
    last = {ident(r): state(r) for r in old} if ident and state else {}
    new = []
    for r in rows:
        k = key(r)
        if k in seen: continue
        if ident and state and last.get(ident(r)) == state(r): continue
        seen.add(k); new.append(r)
        if ident and state: last[ident(r)] = state(r)
    if new:
        needs_nl = False
        if path.exists() and path.stat().st_size > 0:
            with open(path, 'rb') as fh:
                fh.seek(-1, 2); needs_nl = fh.read(1) != b'\n'
        with open(path, 'a') as fh:
            if needs_nl: fh.write('\n')
            for r in new: fh.write(json.dumps(r, separators=(',', ':'), default=str) + '\n')
    return len(new), len(rows) - len(new)


def write_json(path, obj):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    with open(tmp, 'w') as fh: json.dump(obj, fh, indent=1, default=str)
    os.replace(tmp, path)


def out_root(dry_run=False):
    return HERE / ('dryrun' if dry_run else 'logs')

# ---------------------------------------------------------------- pmf helpers (same math as blowout_mixture/common.py)
def cdf_lt(pmf, x):
    if x <= 0: return 0.0
    n = len(pmf); cum = [0.0]
    for v in pmf: cum.append(cum[-1] + v)
    if x >= n: return min(1.0, cum[-1])
    i = int(math.floor(x)); fr = x - i
    return cum[i] + fr * (cum[min(i + 1, n)] - cum[i])


def p_no(pmf, strike, scale=1.0):
    """P(stat < strike) with the distribution mean-scaled by 'scale' (scale=1 -> exactly sum(pmf[:strike]))."""
    tot = sum(pmf)
    if tot <= 0: return None
    pmf = [v / tot for v in pmf]
    if scale <= 0: return 1.0
    if scale == 1.0: return min(1.0, max(0.0, sum(pmf[:strike])))
    return cdf_lt(pmf, (strike - 0.5) / scale + 0.5)


def kalshi_fee(a):
    """Fee formula used by /workspace/lowalt_yes (0.07*a*(1-a) per contract)."""
    return 0.07 * a * (1 - a)
