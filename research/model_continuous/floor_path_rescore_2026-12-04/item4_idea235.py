"""Item 4 (descriptive only): IDEA-235 numbers on graded_complete legs: hit minus cal_cap / raw cal_use / ask by family and ask band. Receipts since Nov 28 (graded_complete rows exist only for Dec 1-3)."""
import json, re, collections, importlib.util, numpy as np
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; B = 2000; rng = np.random.default_rng(20261203)
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
tk = lambda r: r.get('ticker') or r.get('market_ticker')
gc = {r['ticker'] for r in rows if r.get('graded_complete') in (True, 'True')}
P = {tk(r): r for r in rows if r.get('legs')}; LR = json.load(open(f'{SD}/exp180_leg_results.json'))['legs']
asks = collections.defaultdict(list); cals = collections.defaultdict(list); side = {}
for t in gc:
    for l in P[t]['legs']:
        a = v2.ask_of(l)
        if a is not None: asks[(l['ticker'], l['side'])].append(a)
        if l.get('cal_use') is not None: cals[(l['ticker'], l['side'])].append(l['cal_use'])
legs = []; skipped = collections.Counter()
for key, av in asks.items():
    t, sd = key
    if key not in cals: skipped['no cal_use'] += 1; continue
    r = LR.get(t)
    if not r or r.get('status') != 'finalized' or r.get('result') not in ('yes', 'no'): skipped['not finalized/yes-no'] += 1; continue
    a = float(np.mean(av)); c = float(np.mean(cals[key])); ser = t.split('-')[0]; game = t.split('-')[1]; dm = re.match(r'(\d\d[A-Z]{3}\d\d)', game); 
    fam = re.sub(r'(GAME|SPREAD|TOTAL)$', '', ser) if ser.startswith('KXNCAAMB') else ser
    legs.append(dict(t=t, side=sd, fam=fam, ser=ser, game=game, date=game[:7], y=int(r['result'] == sd), ask=a, cal=c, cap=min(a, c)))
print('legs', len(legs), dict(skipped), 'tickets', len(gc))
def cell(L, label):
    if not L: return dict(label=label, n=0)
    y = np.array([l['y'] for l in L], float); out = dict(label=label, n=len(L), n_games=len({l['game'] for l in L}), n_dates=len({l['date'] for l in L}), hit=round(float(y.mean()), 4))
    for nm in ('cap', 'cal', 'ask'):
        v = np.array([l[nm] for l in L]); out[f'mean_{nm}'] = round(float(v.mean()), 4); out[f'hit_minus_{nm}_pp'] = round(float((y.mean() - v.mean()) * 100), 2)
    for key, nm in (('game', 'game'), ('date', 'date')):
        ids = {}; idx = np.array([ids.setdefault(l[key], len(ids)) for l in L]); nC = len(ids); cn = np.bincount(idx, minlength=nC).astype(float)
        for col in ('cap', 'cal', 'ask'):
            cg = np.bincount(idx, weights=y - np.array([l[col] for l in L]), minlength=nC); vals = np.empty(B)
            for b in range(B): w = np.bincount(rng.integers(nC, size=nC), minlength=nC); vals[b] = (w * cg).sum() / max((w * cn).sum(), 1) * 100
            out[f'hit_minus_{col}_{nm}CI95'] = [round(float(np.percentile(vals, 2.5)), 2), round(float(np.percentile(vals, 97.5)), 2)]
    return out
band = lambda a: '<.85' if a < .85 else ('.85-.90' if a < .90 else '.90+')
res = dict(n_graded_complete_tickets=len(gc), n_legs=len(legs), skipped=dict(skipped), dates=sorted({l['date'] for l in legs}), note='graded_complete rows exist only for Dec 1-3 (3 nights): TOO SHORT; date-clustered CI with 3 clusters is not a real CI; legs are our selected high-p legs, counted once')
res['all'] = cell(legs, 'all legs')
for lo, hi in ((0, .85), (.85, .90), (.90, 1.01)): res[f'all|ask {lo}-{hi}'] = cell([l for l in legs if lo <= l['ask'] < hi], f'all ask {lo}-{hi}')
fams = collections.Counter(l['fam'] for l in legs)
res['by_family'] = {f: cell([l for l in legs if l['fam'] == f], f) for f, n in fams.most_common() if n >= 15}
res['by_family_band'] = {f'{f}|{b}': cell([l for l in legs if l['fam'] == f and band(l['ask']) == b], f'{f} ask {b}') for f, n in fams.most_common() if n >= 15 for b in ('<.85', '.85-.90', '.90+') if sum(1 for l in legs if l['fam'] == f and band(l['ask']) == b) >= 10}
res['nba_points_cal_ge_.80'] = cell([l for l in legs if l['ser'] == 'KXNBAPTS' and l['cal'] >= .80], 'NBA points, cal_use>=.80')
json.dump(res, open('results_item4_idea235.json', 'w'), indent=1)
def show(c): print(f"{c['label']:34s} n={c['n']:4d} hit={c.get('hit')} cap={c.get('mean_cap')} cal={c.get('mean_cal')} ask={c.get('mean_ask')} | h-cap {c.get('hit_minus_cap_pp')} g{c.get('hit_minus_cap_gameCI95')} d{c.get('hit_minus_cap_dateCI95')} | h-cal {c.get('hit_minus_cal_pp')} g{c.get('hit_minus_cal_gameCI95')} | h-ask {c.get('hit_minus_ask_pp')} g{c.get('hit_minus_ask_gameCI95')}") if c['n'] else print(c['label'], 0)
show(res['all'])
for k, v in res.items():
    if k.startswith('all|'): show(v)
for sec in ('by_family', 'by_family_band'):
    for v in res[sec].values(): show(v)
show(res['nba_points_cal_ge_.80'])
