"""Context factors vs the Kalshi ask on our logged Kalshi combo legs (data/real_kalshi_combos.jsonl -> scratch_p4_kalshi_feat.pkl).
Baseline B1 = logistic recalibration of logit(Kalshi side ask) fit on earlier legs only. Factor model = B1 + signed factor columns (p4_run.fam_cols).
Informative prices only (0.10 < ask < 0.90). Splits: fixed = train legs with ticker date <= 2026-11-30, test 12-01..12-07; expanding daily walk-forward
(WF) over test days from the 5th distinct date; forward = 12-08..12-09 (train <= 12-07). Game-clustered bootstrap. Output phase4_kalshi_raw.json."""
import sys, json, math, time, numpy as np, pandas as pd
sys.path.insert(0, '/workspace/master-betting/research/matchup_features')
from p2_core import predict, brier, ll, boot, bands
from p4_run import fam_cols, FAMS
D = '/workspace/master-betting/research/matchup_features'
clip = lambda x, a, b: np.clip(x, a, b)

d = pd.read_pickle(f'{D}/scratch_p4_kalshi_feat.pkl')
d = d[d.kind.isin(['prop', 'side', 'total', 'team_total']) & d.gid.notna() & d.sgn.notna() & d.h_rest.notna() & d.a_rest.notna()].copy()
d = d[(d.side_ask > 0.10) & (d.side_ask < 0.90)].copy()
ref = pd.read_pickle(f'{D}/scratch_p4_nhl_refidx.pkl')[['gid', 'crew_pp_opp', 'crew_pim']]
d = d.merge(ref, on='gid', how='left')
d.loc[d.league != 'nhl', ['crew_pp_opp', 'crew_pim']] = np.nan

def cols_for(kind, fam, r):
    if kind == 'team_total':  # own = the team whose total it is; same signed own/opp layout as props
        s = r.sgn.values; o = lambda c: r['o_' + c].values.astype(float); p = lambda c: r['p_' + c].values.astype(float)
        return {'dens_3in4': [s * o('g3in4'), s * p('g3in4')], 'dens_4in6': [s * o('g4in6'), s * p('g4in6')], 'dens_5in8': [s * o('g5in8'), s * p('g5in8')],
                'rest_diff': [s * clip(o('rest') - p('rest'), -3, 3)], 'long_rest': [s * o('longrest'), s * p('longrest')], 'travel': [s * o('travel'), s * p('travel')],
                'tz_cross': [s * o('tz'), s * p('tz')], 'altitude': [s * o('alt_vis'), s * o('alt_home')],
                'road_trip': [s * clip(o('road_n'), 0, 5) / 5, s * clip(p('road_n'), 0, 5) / 5]}.get(fam)
    if fam in ('ref_pp_opp', 'ref_pim'):
        s = r.sgn.values; c = r['crew_' + fam[4:]].values.astype(float)
        return [s * np.nan_to_num(c)]
    return fam_cols(kind, fam, r)

def fit_pred(tr, te, cols):
    if len(te) == 0 or len(tr) < 30: return np.array([])
    return predict(tr, te, cols)[0]

def run_preds(df, cols):
    out = {}
    main = df[df.pt_date <= '2026-12-07']; fwd = df[df.pt_date >= '2026-12-08']
    tr = main[main.pt_date <= '2026-11-30']; te = main[(main.pt_date >= '2026-12-01')]
    out['fixed'] = (te.index, fit_pred(tr, te, cols))
    days = sorted(main.pt_date.unique()); idx, ps = [], []
    for i, dd in enumerate(days):
        if i < 4: continue
        t_ = main[main.pt_date == dd]; p = fit_pred(main[main.pt_date < dd], t_, cols)
        if len(p): idx.append(t_.index); ps.append(p)
    out['wf'] = (np.concatenate(idx), np.concatenate(ps)) if idx else (df.index[:0], np.array([]))
    pf = fit_pred(main, fwd, cols)
    out['fwd'] = (fwd.index, pf) if len(pf) else (fwd.index[:0], np.array([]))
    return out

def pval(e, ci):
    se = (ci[1] - ci[0]) / 3.92
    return 1.0 if se <= 0 else float(math.erfc(abs(e) / se / math.sqrt(2)))

def cmp(df, P1, PF, key, nz):
    idx, p1 = P1[key]; _, pf = PF[key]
    if len(idx) == 0 or len(p1) == 0 or len(pf) == 0: return None
    t = df.loc[idx]; y = t.y.values.astype(float)
    r = dict(n=int(len(t)), games=int(t.event_id.nunique()), n_nonzero=int(nz.loc[idx].sum()), b1_brier=round(brier(p1, y), 5), f_brier=round(brier(pf, y), 5), b1_ll=round(ll(p1, y), 5), f_ll=round(ll(pf, y), 5))
    r['dB'] = round(r['f_brier'] - r['b1_brier'], 5); r['dLL'] = round(r['f_ll'] - r['b1_ll'], 5)
    if t.event_id.nunique() >= 5:
        b = boot(p1, pf, y, t.event_id.values); r['dB_ci'] = b['brier_ci']; r['dLL_ci'] = b['ll_ci']
        one = lambda e, ci: (pval(e, ci) / 2) if e < 0 else (1 - pval(e, ci) / 2)
        r['p1_improve'] = max(one(b['d_brier'], b['brier_ci']), one(b['d_ll'], b['ll_ci']))
    return r

def nights(df, P1, PF, nz):
    idx, p1 = P1['wf']; _, pf = PF['wf']; t = df.loc[idx]; out = []
    for dd in sorted(t.pt_date.unique()):
        m = (t.pt_date == dd).values; y = t.y.values[m].astype(float); n = int(m.sum()); k = int(nz.loc[t.index[m]].sum())
        out.append(dict(night=dd, n=n, n_nonzero=k, d_brier=round(brier(pf[m], y) - brier(p1[m], y), 6), d_ll=round(ll(pf[m], y) - ll(p1[m], y), 6), evaluable=bool(n >= 30 and k >= 5)))
    ev = [r for r in out if r['evaluable']]
    return dict(per_night=out, evaluable=len(ev), won_both=sum(r['d_brier'] < 0 and r['d_ll'] < 0 for r in ev))

results = []; B1c = {}
groups = [('nba', 'prop'), ('nhl', 'prop'), ('nba', 'side'), ('nba', 'total'), ('nba', 'team_total'), ('nhl', 'side'), ('nhl', 'total'), ('ncaab', 'side'), ('ncaab', 'total')]
for lg, kind in groups:
    sub = d[(d.league == lg) & (d.kind == kind)].reset_index(drop=True)
    if len(sub) < 40: continue
    fams = list(FAMS)
    if lg == 'ncaab': fams = [f for f in fams if f not in ('travel', 'tz_cross')]
    if lg == 'nhl': fams = fams + ['ref_pp_opp', 'ref_pim']
    key = (lg, kind)
    B1c[key] = run_preds(sub, [])
    for fam in fams:
        X = cols_for(kind, fam, sub)
        if X is None: continue
        cols = []
        for j, v in enumerate(X): c = f'_x{j}'; sub[c] = v; cols.append(c)
        if fam.startswith('ref_'):
            nz = pd.Series(sub['crew_' + fam[4:]].notna().values & (np.abs(sub['crew_' + fam[4:]].fillna(0).values) > 1e-12), index=sub.index)
        else:
            nz = pd.Series((np.abs(np.column_stack(X)) > 1e-12).any(axis=1), index=sub.index)
        PF = run_preds(sub, cols)
        rec = dict(id=f'{lg}|{kind}|{fam}', league=lg, kind=kind, factor=fam, n_rows=int(len(sub)), n_games=int(sub.event_id.nunique()), n_nonzero_rows=int(nz.sum()))
        for k in ('fixed', 'wf', 'fwd'): rec[k] = cmp(sub, B1c[key], PF, k, nz)
        rec['nights'] = nights(sub, B1c[key], PF, nz) if len(PF['wf'][0]) else None
        results.append(rec)
def holm(ps):
    o = sorted([(p, i) for i, p in enumerate(ps) if p is not None]); m = len(o); run = 0.0; out = {}
    for j, (p, i) in enumerate(o):
        run = max(run, min(1.0, (m - j) * p)); out[i] = run
    return out
hw = holm([(r['wf'] or {}).get('p1_improve') for r in results])
for i, r in enumerate(results): r['holm_wf'] = hw.get(i)
for r in results:
    w, f, n = r['wf'], r['fixed'], r['nights']
    crit = dict(wf_ci_below0=bool(w and w.get('dB_ci') and w['dB_ci'][1] < 0 and w['dLL_ci'][1] < 0), holm_wf_lt05=bool(r['holm_wf'] is not None and r['holm_wf'] < 0.05),
                fixed_improves=bool(f and f['dB'] < 0 and f['dLL'] < 0), nights_ok=bool(n and n['evaluable'] >= 8 and n['won_both'] >= 0.6 * n['evaluable']), enough_rows=bool(w and w['n_nonzero'] >= 100))
    r['criteria'] = crit
    harm = bool(w and w.get('dB_ci') and w['dB_ci'][0] > 0 and w['dLL_ci'][0] > 0)
    if all(crit.values()): r['verdict'] = 'PASS'
    elif w and w['n_nonzero'] < 100: r['verdict'] = 'UNTESTABLE (too few non-zero rows)'
    elif w and f and w['dB'] < 0 and f['dB'] < 0 and w.get('p1_improve', 1) < 0.05 and f.get('p1_improve', 1) < 0.10: r['verdict'] = 'LEAD'
    elif harm: r['verdict'] = 'NO EDGE (significantly worse than B1)'
    else: r['verdict'] = 'NO EDGE'
json.dump(dict(generated=time.strftime('%Y-%m-%d %H:%M:%S'), n_tests=len(results), tests=results), open(f'{D}/phase4_kalshi_raw.json', 'w'), indent=1, default=str)
for r in results:
    w = r['wf'] or {}; f = r['fixed'] or {}; fw = r['fwd'] or {}; n = r['nights'] or {}
    ci = w.get('dB_ci')
    print(f"{r['id']:32s} rows={r['n_rows']:5d} nz={w.get('n_nonzero', 0):5d} fixed={('%+.5f' % f['dB']) if f else '   -   '} WF={('%+.5f' % w['dB']) if w else '  -  '} {('[%+.5f,%+.5f]' % tuple(ci)) if ci else '':22s} nights={n.get('won_both', 0)}/{n.get('evaluable', 0)} p1={w.get('p1_improve', float('nan')):.3f} holm={r['holm_wf'] if r['holm_wf'] is not None else float('nan'):.2f} fwd={('%+.5f n=%d' % (fw['dB'], fw['n'])) if fw else '-'}  {r['verdict']}")
