"""MR-55 D3: Dec 10 ticket legs. (a) mapping check: which of P(Y>=X), P(Y>X), P(Y>=X-1) reproduces the recorded model_p; (b) exact-threshold tally."""
import json, re, pickle, collections, os, sys, math
import numpy as np
ROOT = '/workspace/master-betting'
MK = {'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBA3PT': 'player_threes'}
SN = pickle.load(open('/tmp/mr55/d3_snaps.pkl', 'rb'))   # file -> {(event,athlete): rec}
rows = [json.loads(l) for l in open(f'{ROOT}/data/real_kalshi_combos.jsonl')]
TAGS = ['DEC10B', 'GB50', 'GB100', 'GB250', 'GB500', 'GB1000']
name_of = {}
for r in rows:
    for l in (r.get('legs') or []):
        if isinstance(l, dict) and l.get('ticker') and l.get('leg'): name_of[l['ticker']] = l['leg']
legs = {}   # (ticker, side) -> dict ; also count ticket-legs
tl = 0
for r in rows:
    if r.get('row_type') == 'leg_grades' and r.get('tag') in TAGS and r.get('ref_id', '').startswith('dec10'):
        for l in r['legs']:
            tl += 1
            k = (l['market_ticker'], l['side'])
            cur = legs.get(k)
            if cur is None or (cur['outcome'] == 'unfinalized' and l['outcome'] != 'unfinalized'): legs[k] = dict(l, tags=set())
            legs[k]['tags'].add(r['tag'])
print('ticket-legs', tl, 'unique (ticker,side)', len(legs), collections.Counter(v['outcome'] for v in legs.values()))
# per-file index by normalized name
def norm(s): return re.sub(r'[^a-z ]', '', s.lower().replace('.', '').replace("'", '')).strip()
idx = {f: collections.defaultdict(list) for f in SN}
for f, d in SN.items():
    for key, rec in d.items(): idx[f][norm(rec['name'])].append(rec)
out = []; unmatched = 0
for (t, side), l in legs.items():
    m = re.match(r'(KXNBA(?:PTS|REB|AST|3PT))-.*-(\d+)$', t)
    if not m: continue
    ser, X = m.group(1), int(m.group(2)); mk = MK[ser]
    txt = name_of.get(t, ''); nm = norm(txt.split(':')[0]) if txt else ''
    best = None
    for f in sorted(SN):
        recs = idx[f].get(nm, [])
        if len(recs) != 1 or mk not in recs[0]['mk']: continue
        pmf = recs[0]['mk'][mk]['pmf']
        ge = float(pmf[X:].sum()) if X < len(pmf) else 0.
        cands = {'P(Y>=X)': ge, 'P(Y>X)': float(pmf[X+1:].sum()) if X+1 < len(pmf) else 0., 'P(Y>=X-1)': float(pmf[X-1:].sum()) if X >= 1 else 1.}
        py = {k: (v if side == 'yes' else 1-v) for k, v in cands.items()}
        err = {k: abs(v-l['model_p']) for k, v in py.items()}
        kbest = min(err, key=err.get)
        if best is None or err[kbest] < best['err']: best = dict(file=f, map=kbest, err=err[kbest], errs=err, ge=ge, pmfX=float(pmf[X]) if X < len(pmf) else 0., mean=recs[0]['mk'][mk]['mean'], team=recs[0]['team'])
    rec = dict(ticker=t, side=side, series=ser, X=X, name=txt, model_p=l['model_p'], outcome=l['outcome'], final=l.get('expiration_value'), tags=sorted(l['tags']), side_ask=l['side_ask'])
    if best: rec.update(best)
    else: unmatched += 1
    out.append(rec)
M = [r for r in out if 'map' in r]
tol = 1e-6
res = dict(n_unique_legs=len(out), n_ticket_legs=tl, n_matched_to_snapshot=len(M), n_unmatched=unmatched)
res['mapping_best_match_counts'] = collections.Counter(r['map'] for r in M if r['err'] < tol)
res['n_reproduced_within_1e-6'] = sum(1 for r in M if r['err'] < tol)
res['n_reproduced_within_1e-6_by_P(Y>=X)'] = sum(1 for r in M if r['errs']['P(Y>=X)'] < tol)
res['n_reproduced_within_1e-3_by_P(Y>=X)'] = sum(1 for r in M if r['errs']['P(Y>=X)'] < 1e-3)
res['max_err_P(Y>=X)_among_matched'] = max(r['errs']['P(Y>=X)'] for r in M) if M else None
res['files_used'] = collections.Counter(r['file'] for r in M)
res['unreproduced_examples'] = [dict(t=r['ticker'], side=r['side'], model_p=r['model_p'], errs=r['errs'], file=r['file']) for r in M if r['errs']['P(Y>=X)'] >= tol][:8]
# tally
fin = [r for r in M if r['outcome'] in ('hit', 'miss') and r['final'] not in (None, '')]
res['graded_matched'] = len(fin)
def tally(rs, label):
    rs = [r for r in rs]
    if not rs: return None
    for r in rs: r['fv'] = float(r['final'])
    n = len(rs); miss = sum(1 for r in rs if r['outcome'] == 'miss'); eq = sum(1 for r in rs if r['fv'] == r['X'])
    sum_pmfX = sum(r['pmfX'] for r in rs); sum_ge = sum(r['ge'] for r in rs)
    # leg-level: NO leg missing needs Y>=X
    return dict(label=label, n=n, misses=miss, mean_model_p=float(np.mean([r['model_p'] for r in rs])), hit_rate=1-miss/n, exact_at_line=eq, model_expected_exact=float(sum_pmfX), model_expected_ge=float(sum_ge) if label.startswith('NO') else None)
res['tally'] = {}
for stat in ('KXNBA3PT', 'KXNBAREB', 'KXNBAAST', 'KXNBAPTS'):
    for sd in ('no', 'yes'):
        rs = [r for r in fin if r['series'] == stat and r['side'] == sd]
        res['tally'][f'{sd.upper()}_{stat}'] = tally(rs, f'{sd.upper()}_{stat}')
res['tally']['NO_all'] = tally([r for r in fin if r['side'] == 'no'], 'NO_all')
res['tally']['YES_all'] = tally([r for r in fin if r['side'] == 'yes'], 'YES_all')
# NO legs at X equals final: list them
res['no_exact_at_line_legs'] = [dict(name=r['name'], X=r['X'], final=r['fv'], model_p=r['model_p'], pmfX=r['pmfX'], ask=r['side_ask'], tags=r['tags']) for r in fin if r['side'] == 'no' and r['fv'] == r['X']]
res['no_miss_legs'] = [dict(name=r['name'], X=r['X'], final=r['fv'], model_p=r['model_p'], pmfX=r['pmfX'], ask=r['side_ask'], tags=r['tags']) for r in fin if r['side'] == 'no' and r['outcome'] == 'miss']
# exact-tie count for NO legs: Poisson-binomial tail P(count >= observed) with per-leg prob pmfX (descriptive)
pn = [r['pmfX'] for r in fin if r['side'] == 'no']; obs = sum(1 for r in fin if r['side'] == 'no' and r['fv'] == r['X'])
dp = np.zeros(len(pn)+1); dp[0] = 1
for p in pn:
    dp[1:] = dp[1:]*(1-p) + dp[:-1]*p; dp[0] *= (1-p)
res['no_exact_tie_poisson_binomial'] = dict(n=len(pn), observed=obs, expected=float(sum(pn)), p_ge_observed=float(dp[obs:].sum()))
pm = [1-r['ge'] for r in fin if r['side'] == 'no']; mis = sum(1 for r in fin if r['side'] == 'no' and r['outcome'] == 'miss')
dp = np.zeros(len(pn)+1); dp[0] = 1
for r in [r for r in fin if r['side'] == 'no']:
    p = r['ge']; dp[1:] = dp[1:]*(1-p) + dp[:-1]*p; dp[0] *= (1-p)
res['no_miss_poisson_binomial'] = dict(n=len(pn), observed_misses=mis, expected=float(sum(r['ge'] for r in fin if r['side'] == 'no')), p_ge_observed=float(dp[mis:].sum()))
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results_d3.json'), 'w'), indent=1, default=lambda o: dict(o) if isinstance(o, collections.Counter) else float(o))
print(json.dumps({k: v for k, v in res.items() if k not in ('no_miss_legs', 'tally')}, indent=1, default=str)[:3500])
