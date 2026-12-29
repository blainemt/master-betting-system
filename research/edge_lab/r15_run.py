"""R15 run: walk-forward Kalshi price-dynamics features (see HYPOTHESES_R15.md). Zero network."""
import json, math, re, collections, numpy as np
from datetime import datetime, timedelta, timezone
S = json.load(open('/workspace/master-betting/research/grok_work/edge_hunts_2026-11-14/hunt_b_settlements.json'))
D = json.load(open('/tmp/r15_quotes.json'))
def ts(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))
def pt_date(s):
    d = ts(s); off = -7 if d < datetime(2026, 11, 1, 9, tzinfo=timezone.utc) else -8
    return (d + timedelta(hours=off)).date().isoformat()
fee = lambda p: math.ceil(7 * p * (1 - p)) / 100
mid = lambda q: (q[1] + q[2]) / 2
rows = []; lad = collections.defaultdict(list)
for t, d in D.items():
    lg, eid, start, mk, pn, line = d['meta']
    res = S.get(t)
    if not res or res[0] not in ('yes', 'no', 'scalar') or line is None: continue
    if res[0] == 'scalar':
        if res[2] is None: continue
        pay = float(res[2]); y = None
    else: pay = y = 1.0 if res[0] == 'yes' else 0.0
    L, F, R = d['last'], d['first'], d['ref']
    lt = ts(L[0])
    r = dict(t=t, sport=lg, game=eid, date=pt_date(start), y=y, pay=pay, m=min(max(mid(L), .01), .99), yb=L[1], ya=L[2],
             MOM3H=(mid(L) - mid(R)) if R and (lt - ts(R[0])).total_seconds() >= 3600 else None,
             MOMOPEN=(mid(L) - mid(F)) if (lt - ts(F[0])).total_seconds() >= 7200 else None, LADRES=None)
    part = t.split('-')[2] if t.count('-') >= 2 else ''
    who = pn if mk.startswith('PROP') else re.sub(r'\d+$', '', part) if mk == 'SPREAD' else ''
    lad[(eid, mk, who)].append((line, r)); rows.append(r)
for L in lad.values():
    L.sort(key=lambda x: x[0])
    for i in range(1, len(L) - 1):
        (l0, a), (l1, b), (l2, c) = L[i - 1], L[i], L[i + 1]
        if l2 == l0: continue
        b['LADRES'] = b['m'] - (a['m'] + (c['m'] - a['m']) * (l1 - l0) / (l2 - l0))
lg_ = lambda p: np.log(p / (1 - p))
def fit(X, y, it=50, lam=1e-4):
    w = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + lam * w
        H = (X * (p * (1 - p))[:, None]).T @ X + lam * np.eye(X.shape[1]); s = np.linalg.solve(H, g); w -= s
        if np.abs(s).max() < 1e-9: break
    return w
dates = sorted({r['date'] for r in rows}); test_dates = [d for d in dates if '2026-10-28' <= d <= '2026-11-13']
out = {}; rng_seed = 15
def boot(games, vals_by_game, reps=4000, seed=15):
    g = list(vals_by_game); rng = np.random.default_rng(seed); arr = [np.array(vals_by_game[k]) for k in g]
    return g, arr, rng
for sport in ('nba', 'nhl'):
    for feat in ('MOM3H', 'MOMOPEN', 'LADRES'):
        P = [r for r in rows if r['sport'] == sport and r[feat] is not None]
        oos = []
        coefs = []
        for d in test_dates:
            tr = [r for r in P if r['date'] < d and r['y'] is not None]; te = [r for r in P if r['date'] == d]
            if len(tr) < 500 or not te: continue
            f = np.array([r[feat] for r in tr]); mu, sd = f.mean(), f.std() or 1
            y = np.array([r['y'] for r in tr]); x0 = lg_(np.array([r['m'] for r in tr]))
            wb = fit(np.c_[np.ones(len(tr)), x0], y); wc = fit(np.c_[np.ones(len(tr)), x0, (f - mu) / sd], y); coefs.append(wc[2])
            for r in te:
                xb = lg_(r['m']); pb = 1 / (1 + math.exp(-(wb[0] + wb[1] * xb))); pc = 1 / (1 + math.exp(-(wc[0] + wc[1] * xb + wc[2] * (r[feat] - mu) / sd)))
                o = dict(game=r['game'], date=d, y=r['y'], pay=r['pay'], m=r['m'], pb=pb, pc=pc, bet=None, bctl=None)
                for key, p in (('bet', pc), ('bctl', pb)):
                    ya, yb = r['ya'], r['yb']; na = round(1 - yb, 4)
                    if ya - yb > .0601: continue
                    if .05 <= ya <= .95 and p - ya - fee(ya) > .02: o[key] = r['pay'] - ya - fee(ya), ya + fee(ya)
                    elif .05 <= na <= .95 and (1 - p) - na - fee(na) > .02: o[key] = (1 - r['pay']) - na - fee(na), na + fee(na)
                oos.append(o)
        # per-game aggregates
        G = collections.defaultdict(lambda: np.zeros(8))
        for o in oos:
            a = G[o['game']]
            if o['y'] is not None:
                y = o['y']; ll = lambda p: -(y * math.log(p) + (1 - y) * math.log(1 - p))
                a[0] += ll(o['pb']) - ll(o['pc']); a[1] += 1; a[2] += (o['pb'] - y) ** 2 - (o['pc'] - y) ** 2
                a[7] += ll(o['m']) - ll(o['pc'])
            if o['bet']: a[3] += o['bet'][0]; a[4] += o['bet'][1]; a[5] += 1
            if o['bctl']: a[6] += o['bctl'][0] / max(o['bctl'][1], 1e-9) * 0  # placeholder
        ctl = [o['bctl'] for o in oos if o['bctl']]
        keys = list(G); A = np.array([G[k] for k in keys]); rng = np.random.default_rng(rng_seed)
        def stats(A):
            return (A[:, 0].sum() / max(A[:, 1].sum(), 1), A[:, 3].sum() / max(A[:, 4].sum(), 1e-9), A[:, 2].sum() / max(A[:, 1].sum(), 1), A[:, 7].sum() / max(A[:, 1].sum(), 1))
        pt = stats(A); B = []
        for _ in range(4000):
            B.append(stats(A[rng.integers(0, len(A), len(A))]))
        B = np.array(B)
        nbets = int(A[:, 5].sum()); bgames = int((A[:, 5] > 0).sum())
        res = dict(n_oos=len(oos), n_binary=int(A[:, 1].sum()), games=len(keys), dLL_vs_B=pt[0], dLL_ci=list(np.percentile(B[:, 0], [2.5, 97.5])),
                   p_LL=float((B[:, 0] <= 0).mean()), dBrier_vs_B=pt[2], dBrier_ci=list(np.percentile(B[:, 2], [2.5, 97.5])), dLL_vs_mid=pt[3], dLL_mid_ci=list(np.percentile(B[:, 3], [2.5, 97.5])),
                   bets=nbets, bet_games=bgames, roi=pt[1], roi_ci=list(np.percentile(B[:, 1], [2.5, 97.5])), p_roi=float((B[:, 1] <= 0).mean()) if nbets else 1.0,
                   ctl_bets=len(ctl), ctl_roi=(sum(c[0] for c in ctl) / sum(c[1] for c in ctl)) if ctl else None,
                   coef_median=float(np.median(coefs)) if coefs else None, coef_min=float(min(coefs)) if coefs else None, coef_max=float(max(coefs)) if coefs else None)
        out[f'{sport}_{feat}'] = res; print(sport, feat, json.dumps(res, default=float), flush=True)
ids = {'nba_MOM3H': 'R15-01', 'nhl_MOM3H': 'R15-02', 'nba_MOMOPEN': 'R15-03', 'nhl_MOMOPEN': 'R15-04', 'nba_LADRES': 'R15-05', 'nhl_LADRES': 'R15-06'}
ps = [(k, 'LL', v['p_LL']) for k, v in out.items()] + [(k, 'ROI', v['p_roi']) for k, v in out.items()]
ps.sort(key=lambda x: x[2]); m = len(ps); q = [0] * m; prev = 1
for i in range(m - 1, -1, -1): prev = min(prev, ps[i][2] * m / (i + 1)); q[i] = prev
for (k, e, p), qq in zip(ps, q): out[k]['q_' + e] = qq
for k, v in out.items():
    v['id'] = ids[k]
    v['GO'] = bool(v['q_LL'] <= .1 and v['q_ROI'] <= .1 and v['dLL_ci'][0] > 0 and v['roi_ci'][0] > 0 and v['bets'] >= 200 and v['bet_games'] >= 100 and v['dBrier_vs_B'] > 0)
json.dump(out, open('results_r15.json', 'w'), indent=1, default=float)
print('done')
