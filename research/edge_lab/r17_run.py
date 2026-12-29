"""R17 run (prereg HYPOTHESES_R17.md, commit 3ce3644c). Read-only on /tmp/r17_data.json (from r17_extract.py). Zero network."""
import json, math, re, collections
from datetime import datetime, timedelta, timezone
import numpy as np
from scipy.stats import norm, poisson, skellam
from scipy.optimize import brentq

D = json.load(open('/tmp/r17_data.json'))
def ts(s):
    d = datetime.fromisoformat(s.replace('Z', '+00:00')); return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
def ptdate(s):
    d = ts(s); off = -7 if d < datetime(2026, 11, 1, 9, tzinfo=timezone.utc) else -8
    return (d + timedelta(hours=off)).date().isoformat()
def am2p(a): return 100 / (a + 100) if a > 0 else -a / (-a + 100)
fee = lambda p: math.ceil(7 * p * (1 - p) - 1e-9) / 100  # Kalshi taker fee per contract, as R15
clip = lambda p: min(.99, max(.01, p))
lg = lambda p: math.log(clip(p) / (1 - clip(p)))
TEST = [(datetime(2026, 10, 28) + timedelta(days=i)).date().isoformat() for i in range(18)]  # Oct28..Nov14
PRI = {'T': 18.0, 'M': 13.0}

def book_state(e, cutoff):
    res = {}
    for src in ('Pinnacle', 'FanDuel', 'Bovada'):
        F = e['lines'].get(src, {})
        fas = [f for f in F if ts(f) <= cutoff]
        if not fas: continue
        rows = F[max(fas)]
        st = {}
        tot = collections.defaultdict(dict); spr = collections.defaultdict(dict); ml = {}
        for mk, sel, line, pr in rows:
            if mk == 'TOTAL' and line is not None: tot[line][sel] = am2p(pr)
            elif mk == 'SPREAD' and line is not None:
                key = line if sel == 'home' else -line; spr[key][sel] = am2p(pr)
            elif mk == 'ML': ml[sel] = am2p(pr)
        best = None
        for L, d in tot.items():
            if 'over' in d and 'under' in d:
                p = d['over'] / (d['over'] + d['under'])
                if best is None or abs(p - .5) < abs(best[1] - .5): best = (L, p)
        if best: st['T'] = best
        best = None
        for L, d in spr.items():
            if 'home' in d and 'away' in d:
                p = d['home'] / (d['home'] + d['away'])
                if best is None or abs(p - .5) < abs(best[1] - .5): best = (L, p)
        if best: st['M'] = best
        if 'home' in ml and 'away' in ml: st['ML'] = ml['home'] / (ml['home'] + ml['away'])
        if st: res[src] = st
    return res

def kalshi_ml(e):
    F = e['lines'].get('Kalshi', {})
    best = None
    for fa, rows in F.items():
        d = {sel: am2p(pr) for mk, sel, line, pr in rows if mk == 'ML'}
        if 'home' in d and 'away' in d and (best is None or fa > best[0]): best = (fa, round(d['home'], 2), round(d['away'], 2))
    return best

def nhl_lam(L, p):
    return brentq(lambda l: (1 - poisson.cdf(math.floor(L), l)) - p, .3, 15)
def nhl_split(lam, pml):
    f = lambda r: (1 - skellam.cdf(0, lam * r, lam * (1 - r))) + .5 * skellam.pmf(0, lam * r, lam * (1 - r)) - pml
    try: r = brentq(f, .05, .95)
    except ValueError: r = .05 if f(.05) > 0 else .95
    return lam * r, lam * (1 - r)

games = {}
for eid, e in D.items():
    g = dict(eid=eid, sport=e['league'], date=ptdate(e['start']), ha=e['ha'], aa=e['aa'], hs=e['hs'], as_=e['as_'])
    kml = kalshi_ml(e)
    fas = [v[6] for v in e['ladder'].values()] + ([kml[0]] if kml else [])
    if fas:
        cutoff = min(ts(f) for f in fas)
        bs = book_state(e, cutoff)
        g['nbooks'] = len(bs)
        for k in ('T', 'M'):
            vals = [v[k] for v in bs.values() if k in v]
            if vals: g['b' + k] = vals
        vals = [v['ML'] for v in bs.values() if 'ML' in v]
        if vals: g['bML'] = float(np.median(vals))
    g['kml'] = kml
    g['ladder'] = e['ladder']
    games[eid] = g

def book_mu(g, k, s):
    if k == 'T': return float(np.median([L + s * norm.ppf(clip(p)) for L, p in g['bT']]))
    return float(np.median([-L + s * norm.ppf(clip(p)) for L, p in g['bM']]))
def sig(sport_games, d, k):
    res = []
    for g in sport_games:
        if g['date'] >= d or ('b' + k) not in g: continue
        mu = book_mu(g, k, PRI[k])
        y = g['hs'] + g['as_'] if k == 'T' else g['hs'] - g['as_']
        res.append(y - mu)
    n = len(res); s2 = float(np.mean(np.square(res))) if n else 0
    return math.sqrt((n * s2 + 20 * PRI[k] ** 2) / (n + 20))

def ratings(sport, d):
    G = [g for g in games.values() if g['sport'] == sport and g['date'] < d]
    if len(G) < 30: return None
    teams = sorted({g['ha'] for g in G} | {g['aa'] for g in G}); ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
    X = []; y = []
    for g in G:
        r = np.zeros(2 + 2 * n); r[0] = 1; r[1] = 1; r[2 + ix[g['ha']]] = 1; r[2 + n + ix[g['aa']]] = -1; X.append(r); y.append(g['hs'])
        r = np.zeros(2 + 2 * n); r[0] = 1; r[2 + ix[g['aa']]] = 1; r[2 + n + ix[g['ha']]] = -1; X.append(r); y.append(g['as_'])
    X = np.array(X); y = np.array(y, float)
    P = np.diag([0, 0] + [10.0] * (2 * n))
    beta = np.linalg.solve(X.T @ X + P, X.T @ y)
    def pred(h, a):
        o = lambda t: beta[2 + ix[t]] if t in ix else 0.0
        dd = lambda t: beta[2 + n + ix[t]] if t in ix else 0.0
        return beta[0] + beta[1] + o(h) - dd(a), beta[0] + o(a) - dd(h)
    return pred

def contract_prob(sport, kind, team_home, k, muT=None, muM=None, sT=None, sM=None, mh=None, ma=None):
    if sport == 'nba':
        if kind == 'TOTAL': return 1 - norm.cdf((k - muT) / sT)
        m = muM if team_home else -muM
        if kind == 'SPREAD': return 1 - norm.cdf((k - m) / sM)
        return norm.cdf(muM / sM)
    if kind == 'TOTAL': return 1 - poisson.cdf(math.floor(k), mh + ma)
    a, b = (mh, ma) if team_home else (ma, mh)
    if kind == 'SPREAD': return 1 - skellam.cdf(math.ceil(k + .5) - 1, a, b)
    return (1 - skellam.cdf(0, mh, ma)) + .5 * skellam.pmf(0, mh, ma)

rows = []; sigcache = {}; ratcache = {}
for g in games.values():
    sp, d = g['sport'], g['date']
    if sp == 'nba':
        if d not in sigcache:
            SG = [x for x in games.values() if x['sport'] == 'nba']
            sigcache[d] = (sig(SG, d, 'T'), sig(SG, d, 'M'))
        sT, sM = sigcache[d]
    else: sT = sM = None
    if (sp, d) not in ratcache: ratcache[(sp, d)] = ratings(sp, d)
    R = ratcache[(sp, d)]
    bk = {}
    if sp == 'nba':
        if 'bT' in g: bk['muT'] = book_mu(g, 'T', sT)
        if 'bM' in g: bk['muM'] = book_mu(g, 'M', sM)
    else:
        if 'bT' in g:
            lam = float(np.median([nhl_lam(L, clip(p)) for L, p in g['bT']])); bk['lam'] = lam
            if 'bML' in g: bk['mh'], bk['ma'] = nhl_split(lam, g['bML'])
    rt = None
    if R:
        ph, pa = R(g['ha'], g['aa'])
        rt = dict(muT=ph + pa, muM=ph - pa, mh=max(ph, .3), ma=max(pa, .3))
    base = dict(sport=sp, date=d, game=g['eid'])
    for t, (mk, line, yb, ya, nb, na, fa) in g['ladder'].items():
        if yb is None or ya is None or na is None: continue
        parts = t.split('-'); evc = parts[1][7:]
        if mk == 'TOTAL': k = line; th = True; y = 1.0 if g['hs'] + g['as_'] > k else 0.0
        else:
            team = re.sub(r'\d+$', '', parts[2]); th = evc.endswith(team); k = -line
            mg = (g['hs'] - g['as_']) if th else (g['as_'] - g['hs']); y = 1.0 if mg > k else 0.0
        mid = (yb + ya) / 2
        r = dict(base, kind=mk, ticker=t, y=y, mid=mid, ya=ya, na=na, width=ya - yb)
        pb = None
        if sp == 'nba':
            if mk == 'TOTAL' and 'muT' in bk: pb = contract_prob(sp, mk, th, k, muT=bk['muT'], sT=sT)
            if mk == 'SPREAD' and 'muM' in bk: pb = contract_prob(sp, mk, th, k, muM=bk['muM'], sM=sM)
        else:
            if mk == 'TOTAL' and 'lam' in bk: pb = 1 - poisson.cdf(math.floor(k), bk['lam'])
            if mk == 'SPREAD' and 'mh' in bk: pb = contract_prob(sp, mk, th, k, mh=bk['mh'], ma=bk['ma'])
        r['g_book'] = None if pb is None else lg(pb) - lg(mid)
        r['g_rat'] = lg(contract_prob(sp, mk, th, k, sT=sT, sM=sM, **rt)) - lg(mid) if rt else None
        rows.append(r)
    if g['kml']:
        _, ah, aw = g['kml']
        if 0 < ah < 1 and 0 < aw < 1:
            mid = ah / (ah + aw); y = 1.0 if g['hs'] > g['as_'] else 0.0
            r = dict(base, kind='ML', ticker='ML-' + g['eid'], y=y, mid=mid, ya=ah, na=aw, width=0.0)
            r['g_book'] = lg(g['bML']) - lg(mid) if 'bML' in g else None
            r['g_rat'] = lg(contract_prob(sp, 'ML', True, 0, sT=sT, sM=sM, **rt)) - lg(mid) if rt else None
            rows.append(r)
print('rows', len(rows), collections.Counter((r['sport'], r['kind']) for r in rows), flush=True)

def fit(X, y, ridge=1e-6):
    b = np.zeros(X.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ b)); W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1]); gr = X.T @ (y - p) - ridge * b
        st = np.linalg.solve(H, gr); b += st
        if np.abs(st).max() < 1e-9: break
    return b

def walk(R, feat):
    out = []; coefs = {}
    M = lambda rs, c: np.array([[1, lg(r['mid'])] + ([r[feat]] if c else []) for r in rs])
    for d in TEST:
        tr = [r for r in R if r['date'] < d]; te = [r for r in R if r['date'] == d]
        if len(tr) < 200 or not te: continue
        yt = np.array([r['y'] for r in tr])
        bB = fit(M(tr, 0), yt); bC = fit(M(tr, 1), yt); coefs[d] = (bB.tolist(), bC.tolist())
        pB = 1 / (1 + np.exp(-M(te, 0) @ bB)); pC = 1 / (1 + np.exp(-M(te, 1) @ bC))
        for r, a, b in zip(te, pB, pC): out.append(dict(r, pB=float(a), pC=float(b)))
    return out, coefs

def bets(P, pk):
    B = []
    for r in P:
        p = r[pk]
        if r['kind'] != 'ML' and r['width'] > .06 + 1e-9: continue
        ya, na = r['ya'], r['na']  # ML: na = away-team YES ask
        if .05 <= ya <= .95 and p - ya - fee(ya) > .02: B.append((r['game'], r['y'] - ya - fee(ya), ya + fee(ya)))
        elif .05 <= na <= .95 and (1 - p) - na - fee(na) > .02: B.append((r['game'], (1 - r['y']) - na - fee(na), na + fee(na)))
    return B

rng = np.random.default_rng(17)
def boot_mean(P, f, reps=4000):
    G = collections.defaultdict(list)
    for r in P: G[r['game']].append(f(r))
    keys = list(G); S = np.array([sum(G[k]) for k in keys]); N = np.array([len(G[k]) for k in keys])
    est = S.sum() / N.sum(); I = rng.integers(0, len(keys), (reps, len(keys)))
    bs = S[I].sum(1) / N[I].sum(1)
    return float(est), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), float((bs <= 0).mean()), len(keys)
def boot_roi(B, reps=4000):
    if not B: return None, None, None, 1.0, 0, 0
    G = collections.defaultdict(lambda: [0.0, 0.0])
    for gm, pr, cost in B: G[gm][0] += pr; G[gm][1] += cost
    keys = list(G); Pp = np.array([G[k][0] for k in keys]); C = np.array([G[k][1] for k in keys])
    I = rng.integers(0, len(keys), (reps, len(keys))); bs = Pp[I].sum(1) / C[I].sum(1)
    return float(Pp.sum() / C.sum()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), float((bs <= 0).mean()), len(B), len(keys)
def ll(y, p):
    p = max(min(p, 1 - 1e-12), 1e-12); return y * math.log(p) + (1 - y) * math.log(1 - p)

HYP = [('R17-01', 'nba', ('TOTAL',), 'g_book'), ('R17-02', 'nba', ('SPREAD',), 'g_book'), ('R17-03', 'nhl', ('TOTAL',), 'g_book'),
       ('R17-04', 'nhl', ('SPREAD',), 'g_book'), ('R17-05', 'nba', ('ML',), 'g_book'), ('R17-06', 'nhl', ('ML',), 'g_book'),
       ('R17-07', 'nba', ('TOTAL', 'SPREAD', 'ML'), 'g_rat'), ('R17-08', 'nhl', ('TOTAL', 'SPREAD', 'ML'), 'g_rat')]
results = {}; endpoints = []
for hid, sp, kinds, feat in HYP:
    R = [r for r in rows if r['sport'] == sp and r['kind'] in kinds and r[feat] is not None]
    P, coefs = walk(R, feat)
    res = dict(rows_all=len(R), games_all=len({r['game'] for r in R}), oos_rows=len(P))
    if P:
        dll = boot_mean(P, lambda r: ll(r['y'], r['pC']) - ll(r['y'], r['pB']))
        dbr = boot_mean(P, lambda r: (r['y'] - r['pB']) ** 2 - (r['y'] - r['pC']) ** 2)
        mll = boot_mean(P, lambda r: ll(r['y'], r['pB']) - ll(r['y'], r['mid']))
        res.update(dLL=dll[:3], dLL_p=dll[3], games=dll[4], dBrier=dbr[:3], B_vs_mid_LL=mll[:3],
                   c_last=coefs[max(coefs)][1][-1], c_by_date={k: round(v[1][-1], 4) for k, v in coefs.items()})
        rC = boot_roi(bets(P, 'pC')); rB = boot_roi(bets(P, 'pB'))
        res.update(roi=rC[:3], roi_p=rC[3], bets=rC[4], bet_games=rC[5], control_roi_B=rB[:3], control_bets=rB[4])
        endpoints += [(hid + 'a', dll[3]), (hid + 'b', rC[3])]
    else:
        endpoints += [(hid + 'a', 1.0), (hid + 'b', 1.0)]
    results[hid] = res; print(hid, json.dumps({k: v for k, v in res.items() if k != 'c_by_date'}), flush=True)

def favs(test_only):
    B = []
    for r in rows:
        if r['kind'] != 'ML' or (test_only and r['date'] < TEST[0]): continue
        for ask, y in ((r['ya'], r['y']), (r['na'], 1 - r['y'])):
            if .65 <= ask <= .95: B.append((r['game'], y - ask - fee(ask), ask + fee(ask)))
    return B
f9 = boot_roi(favs(True)); results['R17-09'] = dict(roi=f9[:3], roi_p=f9[3], bets=f9[4], games=f9[5],
                                                   all_dates_descriptive=boot_roi(favs(False)))
endpoints.append(('R17-09', f9[3])); print('R17-09', results['R17-09'])

m = len(endpoints); order = sorted(range(m), key=lambda i: endpoints[i][1]); q = [0] * m; prev = 1.0
for rank, i in reversed(list(enumerate(order, 1))):
    prev = min(prev, endpoints[i][1] * m / rank); q[i] = prev
Q = {endpoints[i][0]: (endpoints[i][1], q[i]) for i in range(m)}
for hid, res in results.items():
    if hid == 'R17-09':
        res['q'] = Q['R17-09'][1]
        res['verdict'] = 'PAPER_GO' if res['q'] <= .10 and res['roi'][1] is not None and res['roi'][1] > 0 and res['games'] >= 100 else 'NOT_GO'
        continue
    res['q_dLL'] = Q[hid + 'a'][1]; res['q_roi'] = Q[hid + 'b'][1]
    go = (res['q_dLL'] <= .10 and res['q_roi'] <= .10 and res.get('dLL') and res['dLL'][1] > 0 and res['roi'][1] is not None
          and res['roi'][1] > 0 and res['bets'] >= 200 and res['bet_games'] >= 60 and res['dBrier'][0] > 0)
    res['verdict'] = 'GO' if go else 'NOT_GO'
results['_meta'] = dict(prereg='3ce3644c', rows=len(rows), rows_by=str(collections.Counter((r['sport'], r['kind']) for r in rows)),
                        book_count_by_game=str(collections.Counter((g['sport'], g.get('nbooks', 0)) for g in games.values())),
                        nba_sigma_by_date={d: [round(x, 2) for x in v] for d, v in sorted(sigcache.items())},
                        test_dates=TEST, endpoints=m, seed=17, reps=4000, Q=Q)
json.dump(results, open('research/edge_lab/results_r17.json', 'w'), indent=1, default=float)
for k, v in Q.items(): print(k, 'p=%.4f q=%.4f' % v)
