"""Shared helpers for the prop edge scan (read-only; no DB writes, no orders)."""
import math, random, collections, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
LEGS = '/workspace/master-betting/research/grok_work/edge_hunt_2026-11-22/legs_%s.json'
FEE = lambda p: 0.07 * p * (1 - p)
SPLIT = '2026-11-13'   # discovery: start < SPLIT ; confirmation (most recent games): start >= SPLIT
BANDS = ((0.01, 0.05), (0.05, 0.15), (0.15, 0.40), (0.40, 0.60), (0.60, 0.85), (0.85, 0.98), (0.98, 1.0))

def band(p):
    for lo, hi in BANDS:
        if lo <= p < hi: return f'{int(round(lo*100))}-{int(round(hi*100))}'
    return None

def game_of(event):
    return event.split('-')[1] if '-' in event else event

def norm_cdf(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))

def cluster_stats(rows, val, cost=None, key='game'):
    """Mean of val with game-clustered SE. Returns dict(n, games, mean, se, lo, hi, p, roi)."""
    n = len(rows)
    if n == 0: return None
    v = [val(r) for r in rows]; m = sum(v) / n
    g = collections.defaultdict(float)
    for r, x in zip(rows, v): g[r[key]] += x - m
    G = len(g)
    se = math.sqrt(sum(x * x for x in g.values())) / n * math.sqrt(G / max(G - 1, 1)) if G > 1 else float('nan')
    p = 2 * (1 - norm_cdf(abs(m) / se)) if se and se > 0 else 1.0
    out = dict(n=n, games=G, mean=m, se=se, lo=m - 1.96 * se, hi=m + 1.96 * se, p=p)
    if cost:
        c = sum(cost(r) for r in rows); out['roi'] = sum(v) / c if c else float('nan')
        out['roi_lo'] = out['lo'] * n / c; out['roi_hi'] = out['hi'] * n / c
    return out

def boot_ci(rows, f, B=2000, key='game', seed=20261122):
    rnd = random.Random(seed)
    gs = collections.defaultdict(list)
    for r in rows: gs[r[key]].append(r)
    keys = list(gs); bs = []
    for _ in range(B):
        s = [r for k in rnd.choices(keys, k=len(keys)) for r in gs[k]]
        try: bs.append(f(s))
        except ZeroDivisionError: pass
    bs.sort(); return bs[int(.025 * len(bs))], bs[int(.975 * len(bs)) - 1]

def bh(pvals, q=0.10):
    """Benjamini-Hochberg: returns list of bools (reject) aligned with pvals."""
    m = len(pvals); order = sorted(range(m), key=lambda i: pvals[i]); k = 0
    for rank, i in enumerate(order, 1):
        if pvals[i] <= q * rank / m: k = rank
    rej = [False] * m
    for rank, i in enumerate(order, 1):
        if rank <= k: rej[i] = True
    return rej
