"""Shared helpers for the forward tracker. Read-only Kalshi market data (public, unauthenticated GETs only; never orders)."""
import json, re, sys, time, urllib.request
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
    with open(path, 'a') as fh:
        for r in uniq: fh.write(json.dumps(r, separators=(',', ':')) + '\n')
    return len(uniq), len(rows) - len(uniq)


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
