"""Shared deterministic research helpers; no operational writes or betting API."""
from pathlib import Path
from datetime import datetime, timezone
import csv
import gzip
import hashlib
import json
import math
import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SEED = 20261102


def stamp(x):
    try:
        t = datetime.fromisoformat(x.replace('Z', '+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (AttributeError, TypeError, ValueError):
        return None


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def save(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, allow_nan=False, default=str) + '\n')


def write_rows(name, rows):
    with gzip.open(OUT / name, 'wt') as f:
        for r in rows:
            f.write(json.dumps(r, allow_nan=False, default=str) + '\n')


def read_rows(name):
    with gzip.open(OUT / name, 'rt') as f:
        return [json.loads(s) for s in f]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def american(x):
    if not number(x) or abs(x) < 100:
        return None
    return 100 / (100 + x) if x > 0 else -x / (100 - x)


def metrics(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    if not len(p):
        return dict(n=0)
    pc = np.clip(p, 1e-6, 1 - 1e-6)
    ece = sum(abs((p-y)[(p >= k/10) & (p < (k+1)/10 if k < 9 else p <= 1)].sum()) for k in range(10)) / len(p)
    return dict(n=len(p), brier=float(np.mean((p-y)**2)),
                logloss=float(np.mean(-y*np.log(pc)-(1-y)*np.log1p(-pc))),
                ece=float(ece), predicted=float(p.mean()), hit=float(y.mean()))


def losses(p, y, kind='logloss'):
    p, y = np.clip(np.asarray(p, float), 1e-6, 1-1e-6), np.asarray(y, float)
    return (p-y)**2 if kind == 'brier' else -y*np.log(p)-(1-y)*np.log1p(-p)


def interval(v, groups, draws=2000, alpha=.05):
    """Cluster bootstrap, preserving the original within-cluster weighting."""
    v = np.asarray(v, float)
    u, inv = np.unique(np.asarray(groups, str), return_inverse=True)
    if len(u) < 2:
        return None
    sums = np.bincount(inv, weights=v)
    counts = np.bincount(inv)
    rng = np.random.default_rng(SEED)
    ix = rng.integers(0, len(u), size=(draws, len(u)))
    b = sums[ix].sum(axis=1) / counts[ix].sum(axis=1)
    return np.quantile(b, [alpha/2, 1-alpha/2]).tolist()


def wilson(w, n, z=1.95996398454):
    if not n:
        return None
    p = w/n
    a = 1 + z*z/n
    return [(p+z*z/(2*n)+sign*z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/a for sign in (-1, 1)]


def table_csv(name, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with (OUT/name).open('w') as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
