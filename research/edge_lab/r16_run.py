"""R16 run (see HYPOTHESES_R16.md). Zero network. Reads /tmp/r16_data.json from r16_extract.py."""
import json, math, statistics, collections, numpy as np
from datetime import datetime, timedelta, timezone
ROOT = '/workspace/master-betting/research/'
import sys; MINB = int(sys.argv[1]) if len(sys.argv) > 1 else 2; TAG = '' if MINB == 2 else '_s1'
S = json.load(open(ROOT + 'grok_work/edge_hunts_2026-11-14/hunt_b_settlements.json'))
X = json.load(open('/tmp/r16_data.json')); K, B = X['K'], X['B']
def ts(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))
def pt_date(s):
    d = ts(s); off = -7 if d < datetime(2026, 11, 1, 9, tzinfo=timezone.utc) else -8
    return (d + timedelta(hours=off)).date().isoformat()
fee = lambda p: math.ceil(round(7 * p * (1 - p), 9)) / 100
def imp(a): return 100 / (a + 100) if a > 0 else -a / (-a + 100)
rows = []; drop = collections.Counter()
for t, (lg, eid, start, mk, pn, line, yb, ya, fa) in K.items():
    if ts(fa) >= ts(start): drop['post_start'] += 1; continue
    d = pt_date(start)
    if not ('2026-10-21' <= d <= '2026-11-13'): drop['date'] += 1; continue
    res = S.get(t)
    if not res or res[0] not in ('yes', 'no', 'scalar'): drop['unsettled'] += 1; continue
    if res[0] == 'scalar':
        if res[2] is None: drop['scalar_na'] += 1; continue
        pay = float(res[2]); y = None
    else: pay = y = 1.0 if res[0] == 'yes' else 0.0
    q = B.get('\t'.join(map(str, (eid, mk, pn, line))))
    if not q: drop['no_book'] += 1; continue
    kf = ts(fa); best = {}
    for kk, sides in q.items():
        src, bfa = kk.split('|', 1)
        if 'over' not in sides or 'under' not in sides: continue
        bt = ts(bfa)
        if not (kf - timedelta(minutes=120) <= bt <= kf and bt < ts(start)): continue
        if src not in best or bt > best[src][0]: best[src] = (bt, sides)
    if len(best) < MINB: drop['lt2books'] += 1; continue
    nvs = {}
    for src, (bt, s) in best.items():
        po, pu = imp(s['over']), imp(s['under']); nvs[src] = po / (po + pu)
    nv = statistics.median(nvs.values())
    rows.append(dict(t=t, sport=lg, game=eid, date=d, mk=mk.replace('PROP:player_', ''), y=y, pay=pay, yb=yb, ya=ya,
                     m=min(max((yb + ya) / 2, .01), .99), nv=nv, pin=nvs.get('Pinnacle'), nb=len(best)))
print('rows', len(rows), dict(drop))
def boot_mean(vals_by_game, reps=4000, seed=16):
    g = list(vals_by_game); rng = np.random.default_rng(seed)
    s = np.array([sum(vals_by_game[k]) for k in g]); n = np.array([len(vals_by_game[k]) for k in g])
    est = s.sum() / n.sum(); bs = []
    for _ in range(reps):
        i = rng.integers(0, len(g), len(g)); bs.append(s[i].sum() / max(n[i].sum(), 1))
    bs = np.array(bs); return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5), float((bs <= 0).mean())
def bets(P, Xth, nvkey='nv'):
    out = []
    for r in P:
        nv = r[nvkey]
        if nv is None: continue
        na = 1 - r['yb']; ya = r['ya']
        cy = ya + fee(ya) if 0 < ya < 1 else 9; cn = na + fee(na) if 0 < na < 1 else 9
        ey, en = nv - cy, (1 - nv) - cn
        if max(ey, en) <= Xth: continue
        if ey >= en: out.append(dict(r, side='yes', cost=cy, roi=(r['pay'] - cy) / cy, edge=ey))
        else: out.append(dict(r, side='no', cost=cn, roi=((1 - r['pay']) - cn) / cn, edge=en))
    return out
def summ(bl):
    G = collections.defaultdict(list)
    for b in bl: G[b['game']].append(b['roi'])
    if not bl: return dict(n=0, games=0, roi=0, lo=0, hi=0, p=1.0)
    e, lo, hi, p = boot_mean(G); return dict(n=len(bl), games=len(G), roi=e, lo=lo, hi=hi, p=p)
lgt = lambda p: np.log(p / (1 - p))
def fit(Xm, y, lam=1e-4):
    w = np.zeros(Xm.shape[1])
    for _ in range(60):
        p = 1 / (1 + np.exp(-Xm @ w)); g = Xm.T @ (p - y) + lam * w
        H = (Xm * (p * (1 - p))[:, None]).T @ Xm + lam * np.eye(Xm.shape[1]); s = np.linalg.solve(H, g); w -= s
        if np.abs(s).max() < 1e-9: break
    return w
res = {}; desc = {}
for sport, ids in (('nba', ('R16-01', 'R16-02', 'R16-05')), ('nhl', ('R16-03', 'R16-04', 'R16-06'))):
    P = [r for r in rows if r['sport'] == sport]
    for i, Xth in zip(ids[:2], (.03, .06)):
        bl = bets(P, Xth); s = summ(bl); s.update(kind='roi', sport=sport, X=Xth,
            wins=sum(1 for b in bl if (b['pay'] if b['side'] == 'yes' else 1 - b['pay']) >= .5),
            yes=sum(b['side'] == 'yes' for b in bl), mean_cost=float(np.mean([b['cost'] for b in bl])) if bl else None)
        res[i] = s
        desc[i] = {'pinnacle_only': summ(bets([r for r in P if r['pin'] is not None], Xth, 'pin')),
                   'yes_side': summ([b for b in bl if b['side'] == 'yes']), 'no_side': summ([b for b in bl if b['side'] == 'no']),
                   'by_market': {m: summ([b for b in bl if b['mk'] == m]) for m in sorted({b['mk'] for b in bl})}}
    F = [r for r in P if r['y'] is not None]; dates = sorted({r['date'] for r in F}); G = collections.defaultdict(list)
    for d in [d for d in dates if '2026-10-28' <= d <= '2026-11-13']:
        tr = [r for r in F if r['date'] < d]; te = [r for r in F if r['date'] == d]
        if len(tr) < 200 or not te: continue
        def mat(R, full): 
            a = lgt(np.array([r['m'] for r in R])); b = lgt(np.clip(np.array([r['nv'] for r in R]), .01, .99))
            return np.column_stack([np.ones(len(R)), a, b] if full else [np.ones(len(R)), a])
        ytr = np.array([r['y'] for r in tr]); yte = np.array([r['y'] for r in te])
        for full in (0, 1): pass
        w0 = fit(mat(tr, 0), ytr); w1 = fit(mat(tr, 1), ytr)
        p0 = np.clip(1 / (1 + np.exp(-mat(te, 0) @ w0)), 1e-6, 1 - 1e-6); p1 = np.clip(1 / (1 + np.exp(-mat(te, 1) @ w1)), 1e-6, 1 - 1e-6)
        ll = lambda p: -(yte * np.log(p) + (1 - yte) * np.log(1 - p))
        for r, g in zip(te, ll(p0) - ll(p1)): G[r['game']].append(float(g))
        desc.setdefault(ids[2] + '_coefs', {})[d] = [float(v) for v in w1]
    e, lo, hi, p = boot_mean(G) if G else (0, 0, 0, 1.0)
    res[ids[2]] = dict(kind='dll', sport=sport, n=sum(len(v) for v in G.values()), games=len(G), roi=e, lo=lo, hi=hi, p=p)
ids = sorted(res); ps = [res[i]['p'] for i in ids]; m = len(ps); order = np.argsort(ps); q = [0] * m; run = 1.0
for k in range(m - 1, -1, -1):
    j = order[k]; run = min(run, ps[j] * m / (k + 1)); q[j] = run
for i, qq in zip(ids, q):
    r = res[i]; r['q'] = float(qq); surv = qq <= .10 and r['lo'] > 0
    r['survivor'] = bool(surv); r['go'] = bool(surv and r['n'] >= 200 and r['games'] >= 100)
json.dump({'results': res, 'descriptive': desc, 'n_rows': len(rows), 'drops': dict(drop)}, open(ROOT + 'edge_lab/results_r16' + TAG + '.json', 'w'), indent=1, default=float)
for i in ids:
    r = res[i]; f = 100 if r['kind'] == 'roi' else 1
    print(i, r['sport'], r['kind'], r.get('X'), r['n'], r['games'], round(r['roi'] * f, 5), [round(r['lo'] * f, 5), round(r['hi'] * f, 5)], 'p', round(r['p'], 4), 'q', round(r['q'], 4), 'surv', r['survivor'], 'go', r['go'], 'wins', r.get('wins'), 'yes', r.get('yes'))
