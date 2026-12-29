"""Strict settlement and compact, game-clustered evaluation helpers."""
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import gzip
import json
import math
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = HERE / 'cache'
PRIOR = ROOT / 'research/codex_allsports_2026-11-02'
VERSION = 'nhl-football-role-v1'
REFERENCE_BE = 3 ** -.5
BUCKETS = [0, .5, .55, .6, .65, .7, .75, .8, .85, .9, .95, 1.000001]


def utc(s):
    d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('Timezone is required')
    return d.astimezone(timezone.utc)


def dump(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def read_rows(path):
    with (gzip.open(path, 'rt') if str(path).endswith('.gz') else open(path)) as f:
        for line in f:
            yield json.loads(line)


def write_rows(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, 'wt') as f:
        for row in rows:
            f.write(json.dumps(row, allow_nan=False) + '\n')


def interval(p, y, ids, draws=600):
    """Bootstrap whole games; preserve multiplicity inside each sampled game."""
    if not len(y):
        return None
    p, y = np.asarray(p), np.asarray(y)
    groups = defaultdict(lambda: np.zeros(3))
    for pi, yi, gid in zip(p, y, ids):
        groups[str(gid)] += [yi, pi, 1]
    if len(groups) < 5:
        return None
    a = np.array(list(groups.values()))
    rng = np.random.default_rng(173)
    samples = a[rng.integers(0, len(a), (draws, len(a)))].sum(axis=1)
    hit = samples[:, 0] / samples[:, 2]
    gap = (samples[:, 0] - samples[:, 1]) / samples[:, 2]
    return dict(hit_95=np.quantile(hit, [.025, .975]).tolist(),
                gap_95=np.quantile(gap, [.025, .975]).tolist())


def stats(rows, buckets=True):
    if not rows:
        return dict(n=0, games=0)
    p = np.clip([r['p'] for r in rows], 1e-9, 1-1e-9)
    y = np.array([r['y'] for r in rows])
    ids = [r['gid'] for r in rows]
    out = dict(n=len(rows), games=len(set(ids)), mean_p=float(p.mean()),
               hit=float(y.mean()), brier=float(np.mean((p-y)**2)),
               logloss=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))))
    out.update(interval(p, y, ids) or {})
    if buckets:
        out['buckets'] = []
        for lo, hi in zip(BUCKETS, BUCKETS[1:]):
            sub = [r for r in rows if lo <= r['p'] < hi]
            out['buckets'].append(dict(lo=lo, hi=min(hi, 1.), **stats(sub, False)))
        out['ece'] = sum(b['n']*abs(b.get('hit', 0)-b.get('mean_p', 0)) for b in out['buckets'])/len(rows)
    return out


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r['sport'], r['market'], r['side'], r['fold'])].append(r)
    return [{'sport': s, 'market': m, 'side': side, 'fold': fold, **stats(rs)}
            for (s, m, side, fold), rs in sorted(groups.items())]


def bucket_support(rows, p):
    lo = math.floor(min(p, .999999)*20)/20
    sub = [r for r in rows if lo <= r['p'] < lo+.05]
    s = stats(sub, False)
    # Support and calibration are distinct from proof of price edge.
    ci=s.get('gap_95',[-1,1])
    s['supported'] = bool(s['n'] >= 100 and s['games'] >= 30 and ci[0]>=-.05 and ci[1]<=.05)
    return dict(lo=lo, hi=lo+.05, **s)


def kalshi_cost(ask, contracts=1, multiplier=1.):
    if not math.isfinite(ask) or not 0 < ask < 1 or contracts < 1 or multiplier < 0:
        raise ValueError('Invalid Kalshi price, count or multiplier')
    # July 7, 2026 schedule: fee plus position cost rounds UP to centicent.
    position = ask*contracts
    return math.ceil((position+.07*multiplier*contracts*ask*(1-ask))*10000-1e-9)/10000/contracts
