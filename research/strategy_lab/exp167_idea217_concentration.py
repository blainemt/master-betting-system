"""Exp 167: IDEA-217 observational same-game concentration markup on fills. Prereg exp167_PREREG_idea217_concentration_markup.md."""
import json, os, glob, math, collections, importlib.util
import numpy as np, pandas as pd
SD = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(f'{SD}/../..'); B = 4000; SEED = 167
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
def num(v):
    return float(v) / 100 if isinstance(v, (int, float)) and v > 1 else float(v) if isinstance(v, (int, float)) and v > 0 else None
def leg_ask164(l):
    side = str(l.get('side') or '').lower()
    if side == 'no':
        if num(l.get('side_ask')) is not None: return num(l['side_ask'])
        if isinstance(l.get('bid_at_place'), (int, float)) and 0 < l['bid_at_place'] < 1: return 1 - l['bid_at_place']
        for kk in ('ask', 'live_ask', 'no_ask', 'price', 'ask_now', 'market_ask'):
            if num(l.get(kk)) is not None: return num(l[kk])
        return None
    if side == 'yes':
        for kk in ('side_ask', 'ask_at_place', 'live_ask', 'ask', 'yes_ask', 'price', 'ask_now', 'market_ask'):
            if num(l.get(kk)) is not None: return num(l[kk])
    return None
FAM = {'H217_nhl_no': lambda t, s: t.startswith('KXNHLPTS') and s == 'no',
       'V217a_nba_yes': lambda t, s: t.startswith('KXNBA') and s == 'yes',
       'V217b_nba_no': lambda t, s: t.startswith('KXNBA') and s == 'no',
       'V217d_ncaab': lambda t, s: t.startswith('KXNCAAMB'),
       'POOLED_any': lambda t, s: True}
cov = collections.Counter(); rows = []; seen = set()
def add(tag, legs, p, night, src, askf):
    ded = {}
    for l in legs:
        if isinstance(l, dict) and l.get('ticker'): ded.setdefault(l['ticker'], l)
    L = list(ded.values())
    if len(L) < 2: cov['drop_n_lt_2'] += 1; return
    qs = [askf(l) for l in L]
    if any(q is None or not (0 < q < 1) for q in qs): cov['drop_missing_leg_ask'] += 1; return
    key = (round(float(p), 5), len(L), night)
    if key in seen: cov['drop_dup'] += 1; return
    seen.add(key)
    row = dict(tag=tag, src=src, night=night, n=len(L), p=float(p), logPI=float(np.sum(np.log(qs))))
    row['y'] = math.log(float(p)) - row['logPI']
    for f, fn in FAM.items():
        g = collections.Counter(l['ticker'].split('-')[1] for l in L if fn(l['ticker'], str(l.get('side')).lower()))
        row['m1_' + f] = max(g.values()) if g else 0
    rows.append(row); cov['kept_' + src] += 1
for line in open(f'{R}/data/real_kalshi_combos.jsonl'):
    if not line.strip(): continue
    r = json.loads(line); f = r.get('legs_file')
    if not f: continue
    placed = str(r.get('placed_at') or '')
    if placed[:10] < '2026-11-21': cov['excl_pre_nov21'] += 1; continue
    p = r.get('yes_price') or ((r['cost'] / r['contracts']) if r.get('cost') and r.get('contracts') else None) or r.get('fill_yes_price')
    if not p or not (0 < p < 1): cov['drop_no_price'] += 1; continue
    f = f if os.path.isabs(f) else os.path.join(R, f)
    if not os.path.exists(f): cov['drop_missing_file'] += 1; continue
    d = json.load(open(f)); L = d if isinstance(d, list) else (d.get('legs') or [])
    add(os.path.basename(f), L, p, placed[:10], 'legs_file', leg_ask164)
for f in sorted(glob.glob(f'{R}/research/live_snipe/dec0[123]_hp/placed_*.json')):
    d = json.load(open(f))
    if not isinstance(d, dict) or not d.get('placed'): cov['receipt_not_placed'] += 1; continue
    p = d.get('fill_yes_price')
    if not isinstance(p, (int, float)) or not (0 < p < 1): cov['receipt_no_price'] += 1; continue
    night = '2026-12-0' + f.split('/dec0')[1][0]
    add(os.path.basename(f), d.get('legs') or [], p, night, 'receipt', v2.ask_of)
D = pd.DataFrame(rows)
def fit(x, col):
    X = np.column_stack([np.ones(len(x)), x[col].values, x.n.values, x.logPI.values])
    return np.linalg.lstsq(X, x.y.values, rcond=None)[0][1]
def est(x, col, seed=SEED):
    nt, nc = int(x[col].sum()), int((1 - x[col]).sum()); nn = int(x.night.nunique())
    res = dict(n=len(x), n_treat=nt, n_control=nc, n_nights=nn, date_min=x.night.min() if len(x) else None, date_max=x.night.max() if len(x) else None)
    if nt < 2 or nc < 2 or len(x) < 6: res['status'] = 'TOO THIN (cannot fit)'; return res
    b = fit(x, col); rng = np.random.default_rng(seed); bt, bn = [], []
    nights = x.night.unique(); byn = {k: x[x.night == k] for k in nights}
    for _ in range(B):
        s = x.iloc[rng.integers(0, len(x), len(x))]
        if s[col].nunique() == 2: bt.append(fit(s, col))
        s = pd.concat([byn[k] for k in rng.choice(nights, len(nights))])
        if s[col].nunique() == 2: bn.append(fit(s, col))
    ci = lambda a: [round(float(np.percentile(a, 2.5)), 3), round(float(np.percentile(a, 97.5)), 3)] if len(a) > 100 else None
    res.update(b_log=round(float(b), 3), markup_x=round(math.exp(b), 3), ci_ticket=ci(bt), ci_night=ci(bn), raw_geo_r_treat=round(float(np.exp(x[x[col] == 1].y.mean())), 3), raw_geo_r_control=round(float(np.exp(x[x[col] == 0].y.mean())), 3),
               status='TOO THIN' if (nt < 5 or nc < 5 or nn < 3) else 'ok')
    return res
out = dict(exp=167, prereg_sha=open(f'{SD}/exp167_PREREG_SHA256.txt').read().split()[0], coverage=dict(cov), n_rows=len(D), nights=sorted(D.night.unique().tolist()), families={})
for f in FAM:
    m = 'm1_' + f; x = D[D[m] >= 1].copy() if f != 'POOLED_any' else D.copy()
    x['treat'] = (x[m] >= 3).astype(int)
    full, tr, te = est(x, 'treat'), est(x[x.night < '2026-12-02'], 'treat'), est(x[x.night >= '2026-12-02'], 'treat')
    v = 'INCONCLUSIVE'
    if 'TOO THIN' in full.get('status', '') or 'TOO THIN' in tr.get('status', '') or 'TOO THIN' in te.get('status', ''): v = 'TOO THIN'
    if full.get('ci_night') and te.get('ci_ticket') and full['ci_night'][0] > 0 and tr.get('b_log', 0) > 0 and te.get('b_log', 0) > 0 and te['ci_ticket'][0] > 0: v = 'CHARGED'
    elif full.get('ci_night') and full['ci_night'][0] <= 0 <= full['ci_night'][1] and abs(full.get('b_log', 9)) < math.log(1.25) and v != 'TOO THIN': v = 'NOT-CHARGED'
    out['families'][f] = dict(full=full, train_lt_dec02=tr, test_ge_dec02=te, verdict=v)
out['m_nongrid'] = '254 + 5 = 259'; out['bonferroni_z'] = round(float(__import__('scipy.stats', fromlist=['norm']).norm.isf(.05 / 259 / 2)), 2)
json.dump(out, open(f'{SD}/exp167_idea217_results.json', 'w'), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
