"""Exp 191 Part C (IDEA-247, redirected). Spec exp191_SPEC_exploratory.md (hash-locked before this ran). Replica legs from floor_path_rescore (NBA points alts)."""
import json, numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'; B = 2000; SEED = 247
D = pd.read_pickle('/tmp/floor_rescore_points_legs.pkl'); D = D[D.has_mu].copy(); D['gm'] = D.gid.astype(str); D['day'] = D.date.astype(str)
def boot_mean(x, col):
    g = x.groupby('gm')[col]; S = g.sum().values; N = g.size().values; n = len(S)
    if n < 2: return None
    rng = np.random.default_rng(SEED); o = np.empty(2000)
    for i in range(2000): k = rng.integers(n, size=n); o[i] = S[k].sum() / N[k].sum()
    return [round(float(np.percentile(o, 2.5)), 3), round(float(np.percentile(o, 97.5)), 3)]
def info(x): return dict(n_legs=int(len(x)), n_games=int(x.gm.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max())
def bucket(x, L, pcol, label):
    x = x.copy(); x['d'] = (x[bc] - x[fc]) * 100; x['e'] = (x.y - x[pcol]) * 100
    out = {}
    for nm, m in (('<=-3', x.d <= -3), ('mid', (x.d > -3) & (x.d < 3)), ('>=+3', x.d >= 3)):
        s = x[m]
        out[nm] = dict(n_legs=0) if len(s) == 0 else dict(**info(s), mean_p=round(float(s[pcol].mean()), 4), hit=round(float(s.y.mean()), 4), hit_minus_p_pp=round(float(s.e.mean()), 3), CI95=boot_mean(s, 'e'),
                                                         flag='TOO SHORT (n_days<14)' if s.day.nunique() < 14 else 'ok')
    return out
def ols(x, ycol, xcols):
    X = np.column_stack([np.ones(len(x))] + [x[c].values for c in xcols]); y = x[ycol].values
    return np.linalg.lstsq(X, y, rcond=None)[0]
def reg_ci(x, ycol, xcols):
    gms = x.gm.unique(); gi = {g: np.where(x.gm.values == g)[0] for g in gms}; rng = np.random.default_rng(SEED); co = ols(x, ycol, xcols); bs = []
    for _ in range(B):
        idx = np.concatenate([gi[g] for g in rng.choice(gms, size=len(gms))]); bs.append(ols(x.iloc[idx], ycol, xcols))
    bs = np.array(bs); return [dict(name=n, coef=round(float(co[i]), 4), CI95=[round(float(np.percentile(bs[:, i], 2.5)), 4), round(float(np.percentile(bs[:, i], 97.5)), 4)]) for i, n in enumerate(['const'] + xcols)]
OUT = dict(spec_sha256=open(f'{SD}/exp191_SHA256_spec.txt').read().split()[0], replica_rows_with_mu=int(len(D)), NHL='V-247a NOT TESTABLE: no NHL replica (points-only NBA)')
for tag, pcol, bc, fc in (('shipped', 'LIVE_shipped', 'BK_shipped', 'FC_shipped'), ('clean', 'LIVE_clean', 'BK_clean', 'FC_clean')):
    P = D[D[pcol] >= .80].copy(); P['d'] = (P[bc] - P[fc]) * 100; P['e'] = (P.y - P[pcol]) * 100
    o = dict(pool=dict(**info(P), mean_p=round(float(P[pcol].mean()), 4), hit=round(float(P.y.mean()), 4), gap_hit_minus_p_pp=round(float(P.e.mean()), 3), CI95=boot_mean(P, 'e')))
    o['d_distribution'] = {q: round(float(P.d.quantile(q)), 2) for q in (.05, .25, .5, .75, .95)}
    o['buckets'] = bucket(P, None, pcol, tag)
    o['control_reg_resid_on_d'] = reg_ci(P, 'e', ['d'])
    P['yy'] = P.y * 100; P['FCp'] = P[fc] * 100; P['BKp'] = P[bc] * 100
    o['control_y_on_FC_BK'] = reg_ci(P, 'yy', ['FCp', 'BKp'])
    if tag == 'shipped':
        P['mt'] = pd.qcut(P.main.rank(method='first'), 3, labels=['low_main', 'mid_main', 'high_main'])
        o['strat_main_tercile'] = {str(t): bucket(g, None, pcol, tag) for t, g in P.groupby('mt', observed=True)}
        o['strat_rung'] = {('on_rung' if r else 'off_rung'): bucket(g, None, pcol, tag) for r, g in P.groupby(P.k % 5 == 0)}
        P['bk_gap'] = (P.y - P[bc]) * 100
        o['dispersion_check_BK_hit_minus_BK_p_by_d_bucket'] = {nm: dict(n_legs=int(m.sum()), gap=round(float(P[m].bk_gap.mean()), 3), CI95=boot_mean(P[m], 'bk_gap')) for nm, m in (('<=-3', P.d <= -3), ('mid', (P.d > -3) & (P.d < 3)), ('>=+3', P.d >= 3)) if m.sum() > 1}
    OUT[tag] = o
s = OUT['shipped']; b = s['buckets']['<=-3']; coef = s['control_reg_resid_on_d'][1]
ok_bucket = b.get('n_legs', 0) >= 200 and b['hit_minus_p_pp'] <= -2.0 and b['CI95'] and b['CI95'][1] < 0
ok_coef = coef['coef'] > 0 and coef['CI95'][0] > 0
OUT['PASS_IDEA247'] = dict(bucket_le_m3_n=b.get('n_legs'), bucket_gap_pp=b.get('hit_minus_p_pp'), bucket_CI=b.get('CI95'), bucket_ok=bool(ok_bucket), coef_d=coef, coef_ok=bool(ok_coef), coverage_ge_1000=bool(s['pool']['n_legs'] >= 1000), PASS=bool(ok_bucket and ok_coef and s['pool']['n_legs'] >= 1000), caveat='replica, not Kalshi-priced, no asks')
# live plan rows: count only
import glob
n = 0
for f in sorted(glob.glob('/workspace/master-betting/research/plans/plan_*.json')):
    x = json.load(open(f)); n += sum(1 for r in x.get('list_a_soft', []) if r.get('book_nb') is not None and r.get('model_incumbent') is not None)
OUT['live_plan_rows_with_both_components_Oct29_Nov5'] = n
json.dump(OUT, open(f'{SD}/exp191_partC_results.json', 'w'), indent=1, default=str)
print(json.dumps(OUT['shipped']['pool'])); print(json.dumps(OUT['shipped']['d_distribution'])); print(json.dumps(OUT['shipped']['buckets'])); print(json.dumps(OUT['shipped']['control_reg_resid_on_d'])); print(json.dumps(OUT['shipped']['control_y_on_FC_BK']))
print('CLEAN', json.dumps(OUT['clean']['buckets']), json.dumps(OUT['clean']['control_reg_resid_on_d']))
print('TERC', json.dumps(OUT['shipped']['strat_main_tercile'])[:1600]); print('RUNG', json.dumps(OUT['shipped']['strat_rung'])[:1200]); print('DISP', json.dumps(OUT['shipped']['dispersion_check_BK_hit_minus_BK_p_by_d_bucket']))
print('PASS', json.dumps(OUT['PASS_IDEA247'])); print('live plan rows', n)
