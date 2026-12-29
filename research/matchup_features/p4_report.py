"""Phase 4 report: one-sided improvement p-values, Holm, verdicts -> phase4_context_factors.json (+ prints table)."""
import json, math, time, numpy as np
D = '/workspace/master-betting/research/matchup_features'
R = json.load(open(f'{D}/phase4_raw_results.json'))['tests']

def se(ci): return (ci[1] - ci[0]) / 3.92
def p_improve(e, ci):  # one-sided: H1 = factor lowers the loss (d < 0)
    s = se(ci)
    return 1.0 if s <= 0 else float(0.5 * math.erfc(-(e / s) / math.sqrt(2)))  # = Phi(e/s)

def get(r, blk):
    b = r.get(blk)
    if b and 'boot' not in b:  # too few games for a bootstrap (e.g. 2-game forward day): point estimate only
        return dict(dB=round(b['f_brier'] - b['b1_brier'], 5), dB_ci=None, dLL=round(b['f_ll'] - b['b1_ll'], 5), dLL_ci=None, p1=None, p2=None, n=b['n'], games=b['games'], n_nz=b['n_nonzero'], b1=b['b1_brier'], fb=b['f_brier'], note='point estimate only (<5 games)')
    if not b: return None
    x = b['boot']; return dict(dB=x['d_brier'], dB_ci=x['brier_ci'], dLL=x['d_ll'], dLL_ci=x['ll_ci'], p1=max(p_improve(x['d_brier'], x['brier_ci']), p_improve(x['d_ll'], x['ll_ci'])),
                               p2=b['p'], n=b['n'], games=b['games'], n_nz=b['n_nonzero'], b1=b['b1_brier'], fb=b['f_brier'])

def holm(ps):
    ix = sorted([(p, i) for i, p in enumerate(ps) if p is not None]); m = len(ix); run = 0; out = {}
    for j, (p, i) in enumerate(ix): run = max(run, min(1, (m - j) * p)); out[i] = run
    return out

rows = []
for r in R:
    rows.append(dict(id=r['id'], dataset=r['dataset'], kind=r['kind'], factor=r['factor'], fixed=get(r, 'fixed'), wf=get(r, 'wf'), fwd=get(r, 'fwd'),
                     nights=r['nights'] and {k: r['nights'][k] for k in ('evaluable', 'won_brier', 'won_both')}, coef_all=r['coef_all'], coef_fixed=r['coef_fixed'],
                     n_nonzero_rows=r['n_nonzero_rows'], bands_wf=dict(b1=(r['wf'] or {}).get('bands_b1'), factor=(r['wf'] or {}).get('bands_factor')),
                     per_night=r['nights'] and r['nights']['per_night']))
hw = holm([x['wf']['p1'] if x['wf'] else None for x in rows]); hf = holm([x['fixed']['p1'] if x['fixed'] else None for x in rows])
for i, x in enumerate(rows):
    x['holm_wf'] = hw.get(i); x['holm_fixed'] = hf.get(i)
    w, f, n = x['wf'], x['fixed'], x['nights']
    crit = dict(
        wf_ci_below0=bool(w and w['dB_ci'][1] < 0 and w['dLL_ci'][1] < 0), holm_wf_lt05=bool(x['holm_wf'] is not None and x['holm_wf'] < 0.05),
        fixed_improves=bool(f and f['dB'] < 0 and f['dLL'] < 0), nights_ok=bool(n and n['evaluable'] >= 8 and n['won_both'] >= 0.6 * n['evaluable']),
        enough_rows=bool(w and w['n_nz'] >= 100))
    x['criteria'] = crit
    harm = bool(w and w['dB_ci'][0] > 0 and w['dLL_ci'][0] > 0)
    if all(crit.values()): x['verdict'] = 'PASS (freeze for forward scoring)'
    elif w and w['n_nz'] < 100: x['verdict'] = 'UNTESTABLE (too few non-zero rows)'
    elif w and f and w['dB'] < 0 and f['dB'] < 0 and w['p1'] < 0.05 and f['p1'] is not None and f['p1'] < 0.10: x['verdict'] = 'LEAD (monitor; fails Holm/gate)'
    elif harm: x['verdict'] = 'NO EDGE (significantly worse than B1)'
    else: x['verdict'] = 'NO EDGE'
ds = {}
for r in R:
    k = (r['dataset'], r['kind'])
    if k in ds: continue
    w, f = r['wf'], r['fixed']
    ds[k] = dict(dataset=r['dataset'], kind=r['kind'], rows=r['n_rows'], fixed_test_n=f['n'] if f else None, fixed_test_games=f['games'] if f else None, wf_test_n=w['n'], wf_test_games=w['games'],
                 fixed_b1_brier=f['b1_brier'] if f else None, wf_b1_brier=w['b1_brier'], fwd_n=(r['fwd'] or {}).get('n'))
try: bias = json.load(open(f'{D}/phase4_bias.json'))
except Exception: bias = None
out = dict(generated=time.strftime('%Y-%m-%d %H:%M:%S'), n_tests=len(rows), datasets=list(ds.values()), descriptive_bias_props=bias,
           rules=dict(PASS='all of: WF dBrier CI and dLL CI upper bound < 0; Holm(one-sided WF p) < 0.05 over all tests; fixed-split dBrier<0 and dLL<0; >= 8 evaluable WF nights (n>=30 rows, >=5 non-zero) with >=60% won on both Brier and LL; >= 100 non-zero WF rows',
                       LEAD='WF and fixed dBrier < 0, WF one-sided p < 0.05, fixed one-sided p < 0.10 (fails Holm and/or gate: monitor only)', UNTESTABLE='< 100 non-zero WF rows'),
           n_tests_total=len(rows), holm_family='all %d tests, one-sided improvement p = max(p_Brier, p_LL) from the walk-forward pooled bootstrap' % len(rows), tests=rows)
json.dump(out, open(f'{D}/phase4_context_factors.json', 'w'), indent=1, default=str)
print('verdicts:', {v: sum(1 for x in rows if x['verdict'] == v) for v in sorted({x['verdict'] for x in rows})})
print(f"{'id':44s} {'n_nz':>6s} {'fixed dB':>9s} {'WF dB [CI]':>26s} {'WF dLL':>8s} {'nights':>9s} {'p1':>6s} {'holm':>6s} fwd")
for x in rows:
    w, f, n, fw = x['wf'], x['fixed'], x['nights'], x['fwd']
    print(f"{x['id']:44s} {x['n_nonzero_rows']:6d} {f['dB'] if f else float('nan'):+9.5f} {w['dB']:+.5f} [{w['dB_ci'][0]:+.5f},{w['dB_ci'][1]:+.5f}] {w['dLL']:+8.5f} {str(n['won_both'])+'/'+str(n['evaluable']) if n else '-':>9s} {w['p1']:6.3f} {x['holm_wf']:6.3f} {('%+.5f n=%d g=%d' % (fw['dB'], fw['n'], fw['games'])) if fw else '-'}   {x['verdict'][:10]}")
