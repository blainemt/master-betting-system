"""Frozen tests from PREREG.md. Run: python3 -m research.kalshi_postmortem.analyze"""
import json, math
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import nbinom
ROOT = Path(__file__).resolve().parents[2]; HERE = Path(__file__).parent
RNG = np.random.default_rng(20261021); REPS = 2000

def boot(df, stat, cluster='gid'):
    """Game-clustered bootstrap of stat(df). Returns est, lo, hi, two-sided p."""
    est = stat(df); g = df.groupby(cluster).indices; keys = np.array(list(g)); vals = []
    idx = [g[k] for k in keys]
    for _ in range(REPS):
        pick = RNG.integers(0, len(keys), len(keys))
        vals.append(stat(df.iloc[np.concatenate([idx[i] for i in pick])]))
    v = np.array(vals); p = min(1.0, 2 * min((v <= 0).mean(), (v >= 0).mean()) + 1 / REPS)
    return dict(est=float(est), lo=float(np.quantile(v, .025)), hi=float(np.quantile(v, .975)), p=float(p), n=len(df), games=len(keys))

gap = lambda col: (lambda d: (d.y - d[col]).mean())
out = {'tests': {}, 'descriptive': {}}

# H1 near-lock calibration
st = pd.read_pickle(ROOT / 'data/parlay_cache/strict.pkl'); st = st[0] if isinstance(st, tuple) else st
st = st.dropna(subset=['p', 'y']); st['gid'] = st['game'].astype(str)
for kind in ('MAIN', 'ALT'):
    for lo, hi in ((.90, .95), (.95, .99)):
        for sp in ('all', 'nba', 'nfl', 'nhl'):
            d = st[(st.kind == kind) & (st.p >= lo) & (st.p < hi) & ((st.sport == sp) if sp != 'all' else True)]
            if len(d) < 30: continue
            r = boot(d, gap('p')); r.update(mean_p=float(d.p.mean()), hit=float(d.y.mean()))
            out['tests' if kind == 'MAIN' else 'descriptive'][f'H1|{kind}|{sp}|[{lo},{hi})'] = r

# H4 model far above price (MAIN)
m = st[(st.kind == 'MAIN')].dropna(subset=['c2'])
d = m[(m.c2 - m.p) >= .10]
r = boot(d, lambda x: ((x.c2 - x.y) ** 2).mean() - ((x.p - x.y) ** 2).mean())
r.update(mean_c2=float(d.c2.mean()), mean_p=float(d.p.mean()), hit=float(d.y.mean()))
out['tests']['H4|MAIN|c2-p>=0.10|Brier(c2)-Brier(p)'] = r
del st, m

# H2/H3/H5 NBA low strikes from NegBin tails
STRIKES = {'threes': [1, 2], 'rebounds': [2, 4, 6], 'assists': [2, 4], 'points': [10, 15]}
legs = []
for stat, ks in STRIKES.items():
    s = pd.read_pickle(ROOT / f'data/projection_cache/nba_{stat}_scored.pkl').dropna(subset=['mu', 'alpha', 'actual'])
    s = s.sort_values('line').drop_duplicates(['gid', 'pid'])  # one row per player-game
    n = 1 / s.alpha; q = n / (n + s.mu)
    for k in ks:
        x = s[['gid', 'pid', 'date', 'starter_ewm5', 'back_to_back', 'strength_differential', 'actual']].copy()
        x['p'] = nbinom.sf(k - 1, n, q); x['y'] = (x.actual >= k).astype(int); x['stat'] = stat; x['k'] = k
        legs.append(x[(x.p >= .70) & (x.p <= .97)])
L = pd.concat(legs, ignore_index=True); L['gid'] = L.gid.astype(str); L['season25'] = pd.to_datetime(L.date) >= '2025-10-01'
for stat in ['all', *STRIKES]:
    d = L if stat == 'all' else L[L.stat == stat]
    r = boot(d, gap('p')); r.update(mean_p=float(d.p.mean()), hit=float(d.y.mean())); out['tests'][f'H2|nba|{stat}'] = r
for lo, hi in ((.70, .80), (.80, .90), (.90, .97)):
    d = L[(L.p >= lo) & (L.p < hi)]; out['descriptive'][f'H2|bucket|[{lo},{hi})'] = dict(n=len(d), mean_p=float(d.p.mean()), hit=float(d.y.mean()))
d = L[L.season25]; out['descriptive']['H2|nba|all|2025+'] = dict(n=len(d), mean_p=float(d.p.mean()), hit=float(d.y.mean()))
L['A'] = ((L.starter_ewm5 >= .8) & (L.back_to_back == 0)).astype(int)
diff = lambda d: (d[d.A == 1].y - d[d.A == 1].p).mean() - (d[d.A == 0].y - d[d.A == 0].p).mean()
r = boot(L, diff); r.update(A_n=int(L.A.sum()), A_gap=float((L[L.A == 1].y - L[L.A == 1].p).mean()), B_gap=float((L[L.A == 0].y - L[L.A == 0].p).mean()))
out['tests']['H3|nba|starter&noB2B minus rest'] = r
thr = L.strength_differential.abs().quantile(.8); L['B'] = (L.strength_differential.abs() >= thr).astype(int)
diffb = lambda d: (d[d.B == 1].y - d[d.B == 1].p).mean() - (d[d.B == 0].y - d[d.B == 0].p).mean()
r = boot(L.dropna(subset=['strength_differential']), diffb); r.update(threshold=float(thr), B_gap=float((L[L.B == 1].y - L[L.B == 1].p).mean()))
out['tests']['H5|nba|blowout-proxy minus rest'] = r

# BH
keys = sorted(out['tests'], key=lambda k: out['tests'][k]['p']); M = len(keys)
for i, k in enumerate(keys, 1): out['tests'][k]['bh_crit'] = .10 * i / M
cut = max([i for i, k in enumerate(keys, 1) if out['tests'][k]['p'] <= .10 * i / M], default=0)
for i, k in enumerate(keys, 1): out['tests'][k]['bh_reject'] = i <= cut
(HERE / 'results.json').write_text(json.dumps(out, indent=1))
for k, v in out['tests'].items(): print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()})
for k, v in out['descriptive'].items(): print('D', k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()})
