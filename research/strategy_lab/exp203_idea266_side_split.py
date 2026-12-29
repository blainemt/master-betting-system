"""Exp 203: IDEA-266 CBB total-YES vs spread-NO (+V-266a NBA). Spec exp203_SPEC_exploratory.md (SHA in exp203_SHA256_spec.txt). Read-only on research/forward_tracker."""
import json, collections, numpy as np, os
FT = '/workspace/master-betting/research/forward_tracker'; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exp203_idea266_results.json')
SEED = 20261208; B = 2000
res = {}
for l in open(f'{FT}/results.jsonl'):
    r = json.loads(l)
    if r.get('result') in ('yes', 'no'): res[r['ticker']] = r['result']
last = {}
for l in open(f'{FT}/log.jsonl'):
    r = json.loads(l)
    if r.get('src') != 'live' or r.get('market') not in ('total', 'spread') or r.get('sport') not in ('ncaab', 'nba'): continue
    if not (r['logged_at'] < r['tip']): continue   # same-offset ISO strings (-08:00)
    k = (r['ticker'], r['side'])
    if k not in last or r['logged_at'] > last[k]['logged_at']: last[k] = r
legs = []
for (t, s), r in last.items():
    d = r['tip'][:10]
    if t not in res or not ('2026-12-03' <= d <= '2026-12-07'): continue
    a = r.get('ask')
    if a is None or not (0.70 <= a <= 0.95): continue
    y = 1.0 if res[t] == s else 0.0
    legs.append(dict(sport=r['sport'], game=r['game_id'], d=d, mkt=r['market'], side=s, a=a, y=y, r=y - a - 0.07 * a * (1 - a), cal=r.get('cal_p'), t=t))
def pick(L, mode):
    g = collections.defaultdict(list)
    for x in L: g[(x['sport'], x['game'], x['mkt'], x['side'])].append(x)
    rng = np.random.default_rng(SEED); out = []
    for k in sorted(g):
        v = sorted(g[k], key=lambda x: x['t'])
        if mode == 'random': out.append(v[int(rng.integers(len(v)))])
        elif mode == 'mid': out.append(min(v, key=lambda x: (abs(x['a'] - .825), x['t'])))
        else: out += v
    return out
def arm(L, mkt, side): return [x for x in L if x['mkt'] == mkt and x['side'] == side]
def stat(A, Bv=None, seed=SEED):
    games = sorted({x['game'] for x in A + (Bv or [])})
    if not games: return None
    gi = {g: i for i, g in enumerate(games)}
    def sums(L):
        s = np.zeros(len(games)); n = np.zeros(len(games))
        for x in L: s[gi[x['game']]] += x['r']; n[gi[x['game']]] += 1
        return s, n
    sa, na = sums(A)
    if Bv is not None: sb, nb = sums(Bv)
    def est(i):
        ea = sa[i].sum() / na[i].sum() if na[i].sum() else np.nan
        if Bv is None: return ea
        eb = sb[i].sum() / nb[i].sum() if nb[i].sum() else np.nan
        return ea - eb
    allidx = np.arange(len(games)); e = est(allidx)
    rng = np.random.default_rng(seed); bs = np.array([est(rng.integers(0, len(games), len(games))) for _ in range(B)]); bs = bs[~np.isnan(bs)]
    lo, hi = np.percentile(bs, [2.5, 97.5]); se = bs.std()
    o = dict(est_pp=round(e * 100, 2), ci95_pp=[round(lo * 100, 2), round(hi * 100, 2)], z=round(e / se, 2) if se else None, n_games=len(games), n_days=len({x['d'] for x in A + (Bv or [])}), n_A=len(A))
    if A: o.update(hit_A=round(np.mean([x['y'] for x in A]), 4), ask_A=round(np.mean([x['a'] for x in A]), 4))
    if Bv is not None:
        o['n_B'] = len(Bv)
        if Bv: o.update(hit_B=round(np.mean([x['y'] for x in Bv]), 4), ask_B=round(np.mean([x['a'] for x in Bv]), 4))
    return o
out = dict(spec_sha256=open(os.path.join(os.path.dirname(OUT), 'exp203_SHA256_spec.txt')).read().split()[0], n_legs_all=len(legs))
for sport in ('ncaab', 'nba'):
    S = {}
    for mode in ('random', 'mid', 'all'):
        P = pick([x for x in legs if x['sport'] == sport], mode); M = {}
        for lab, sl in (('ALL', P), ('DISC_dec03_04', [x for x in P if x['d'] <= '2026-12-04']), ('HOLD_dec05_07', [x for x in P if x['d'] >= '2026-12-05'])):
            M[lab] = dict(D_totYES_minus_sprNO=stat(arm(sl, 'total', 'yes'), arm(sl, 'spread', 'no')), D_totNO_minus_sprYES=stat(arm(sl, 'total', 'no'), arm(sl, 'spread', 'yes')),
                          **{f'{m}_{s}': stat(arm(sl, m, s)) for m in ('total', 'spread') for s in ('yes', 'no')})
        if mode == 'random':
            for lab, lo_, hi_ in (('band_70_85', .70, .85), ('band_85_95', .85, .951)):
                sl = [x for x in P if lo_ <= x['a'] < hi_]; M[lab] = dict(D_totYES_minus_sprNO=stat(arm(sl, 'total', 'yes'), arm(sl, 'spread', 'no')))
        S[mode] = M
    out[sport] = S
p = out['ncaab']['random']['ALL']['D_totYES_minus_sprNO']
out['PRIMARY'] = p; out['PASS'] = bool(p and (p['ci95_pp'][0] > 0 or p['ci95_pp'][1] < 0) and p['n_games'] >= 100 and p['n_days'] >= 4)
json.dump(out, open(OUT, 'w'), indent=1); print(json.dumps(out, indent=1))
