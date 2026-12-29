"""Phase 4 runner: rest / schedule-density / travel / altitude / road-trip factors vs B1, out of sample.
B1 = logistic recalibration of logit(base probability) fit on the training window only (base = model_prob for props, Kalshi ask for NBA/NHL game
markets, de-vigged DK/ESPN close for NCAAB). Factor model = B1 + signed factor columns (same logistic ridge as p2_core.fit).
Splits: 'dated' = fixed train <= 2026-11-30 / test 12-01..12-07 + expanding walk-forward (WF, test days 5th day..12-07), forward = 12-08+ (train on <= 12-07);
        'hist' (NCAAB only) = train seasons 2024-25, test season 2026, daily expanding WF over season 2026.
Game-clustered bootstrap (1000) 95% CIs of (factor - B1). Holm over ALL tests on the WF p = max(p_brier, p_ll). Writes phase4_context_factors.json."""
import sys, json, math, time, numpy as np, pandas as pd
sys.path.insert(0, '/workspace/master-betting/research/matchup_features')
from p2_core import predict, brier, ll, boot, bands

D = '/workspace/master-betting/research/matchup_features'
clip = lambda x, a, b: np.clip(x, a, b)

# ---------------------------------------------------------------- factor definitions
def fam_cols(kind, fam, r, has_travel=True):
    """-> (DataFrame of signed columns or None if not applicable). kind: prop | side | total."""
    s = r.sgn.values
    if kind == 'prop':
        o = lambda c: r['o_' + c].values.astype(float); p = lambda c: r['p_' + c].values.astype(float)
        return {
            'dens_3in4': [s * o('g3in4'), s * p('g3in4')], 'dens_4in6': [s * o('g4in6'), s * p('g4in6')], 'dens_5in8': [s * o('g5in8'), s * p('g5in8')],
            'rest_diff': [s * clip(o('rest') - p('rest'), -3, 3)], 'long_rest': [s * o('longrest'), s * p('longrest')],
            'travel': [s * o('travel'), s * p('travel')], 'tz_cross': [s * o('tz'), s * p('tz')],
            'altitude': [s * o('alt_vis'), s * o('alt_home')],
            'road_trip': [s * clip(o('road_n'), 0, 5) / 5, s * clip(p('road_n'), 0, 5) / 5]}.get(fam)
    h = lambda c: r['h_' + c].values.astype(float); a = lambda c: r['a_' + c].values.astype(float)
    if kind == 'side':  # sgn = +1 home side: home-minus-away fatigue difference
        return {
            'dens_3in4': [s * (h('g3in4') - a('g3in4'))], 'dens_4in6': [s * (h('g4in6') - a('g4in6'))], 'dens_5in8': [s * (h('g5in8') - a('g5in8'))],
            'rest_diff': [s * clip(h('rest') - a('rest'), -3, 3)], 'long_rest': [s * (h('longrest') - a('longrest'))],
            'travel': [s * (h('travel') - a('travel'))], 'tz_cross': [s * (h('tz') - a('tz'))],
            'altitude': [s * h('alt_home')],
            'road_trip': [s * (clip(h('road_n'), 0, 5) - clip(a('road_n'), 0, 5)) / 5]}.get(fam)
    if kind == 'total':  # sgn = +1 over: combined load of both teams
        return {
            'dens_3in4': [s * (h('g3in4') + a('g3in4'))], 'dens_4in6': [s * (h('g4in6') + a('g4in6'))], 'dens_5in8': [s * (h('g5in8') + a('g5in8'))],
            'rest_level': [s * (clip(h('rest'), 0, 4) + clip(a('rest'), 0, 4) - 3) / 2], 'long_rest': [s * (h('longrest') + a('longrest'))],
            'travel': [s * (h('travel') + a('travel'))], 'tz_cross': [s * (h('tz') + a('tz'))],
            'altitude': [s * h('alt_home')],
            'road_trip': [s * (clip(h('road_n'), 0, 5) + clip(a('road_n'), 0, 5)) / 5]}.get(fam)

FAMS = ['dens_3in4', 'dens_4in6', 'dens_5in8', 'rest_diff', 'rest_level', 'long_rest', 'travel', 'tz_cross', 'altitude', 'road_trip']

# ---------------------------------------------------------------- split engines
def _fit_pred(tr, te, cols):
    if len(te) == 0: return np.array([])
    return predict(tr, te, cols)[0]

def run_preds(df, cols, mode):
    """returns dict with arrays aligned to df index subsets: fixed(te idx,p), wf(te idx,p), fwd(te idx,p), coefs."""
    out = {}
    if mode == 'dated':
        main = df[df.pt_date <= '2026-12-07']; fwd = df[df.pt_date >= '2026-12-08']
        tr = main[main.pt_date <= '2026-11-30']; te = main[main.pt_date >= '2026-12-01']
        out['fixed'] = (te.index, _fit_pred(tr, te, cols)); out['coef_fixed'] = predict(tr, te.iloc[:2], cols)[1] if len(te) else None
        days = sorted(main.pt_date.unique()); idx, ps = [], []
        for i, dd in enumerate(days):
            if i < 4: continue
            t_ = main[main.pt_date == dd]
            if t_.empty: continue
            idx.append(t_.index); ps.append(_fit_pred(main[main.pt_date < dd], t_, cols))
        out['wf'] = (np.concatenate(idx), np.concatenate(ps))
        out['fwd'] = (fwd.index, _fit_pred(main, fwd, cols)) if len(fwd) else (fwd.index, np.array([]))
        out['coef_all'] = predict(main, main.iloc[:2], cols)[1]
    else:  # hist
        main = df
        tr = main[main.season < 2026]; te = main[main.season == 2026]
        out['fixed'] = (te.index, _fit_pred(tr, te, cols)); out['coef_fixed'] = predict(tr, te.iloc[:2], cols)[1]
        days = sorted(te.pt_date.unique()); idx, ps = [], []
        for dd in days:
            t_ = te[te.pt_date == dd]; idx.append(t_.index)
            ps.append(_fit_pred(main[(main.season < 2026) | ((main.season == 2026) & (main.pt_date < dd))], t_, cols))
        out['wf'] = (np.concatenate(idx), np.concatenate(ps))
        out['fwd'] = (df.index[:0], np.array([])); out['coef_all'] = out['coef_fixed']
    return out

def pval(e, ci):
    se = (ci[1] - ci[0]) / 3.92
    return 1.0 if se <= 0 else float(math.erfc(abs(e) / se / math.sqrt(2)))

def compare(df, P1, PF, key, nz, min_games=5):
    idx, p1 = P1[key]; idxf, pf = PF[key]
    if len(idx) == 0: return None
    assert (np.asarray(idx) == np.asarray(idxf)).all()
    t = df.loc[idx]; y = t.y.values.astype(float); g = t.event_id.values
    r = dict(n=int(len(t)), games=int(t.event_id.nunique()), n_nonzero=int(nz.loc[idx].sum()), b1_brier=round(brier(p1, y), 5), f_brier=round(brier(pf, y), 5),
             b1_ll=round(ll(p1, y), 5), f_ll=round(ll(pf, y), 5))
    if t.event_id.nunique() >= min_games:
        b = boot(p1, pf, y, g); r.update(boot=b, p_brier=pval(b['d_brier'], b['brier_ci']), p_ll=pval(b['d_ll'], b['ll_ci']))
        r['p'] = max(r['p_brier'], r['p_ll'])
    return r, t, p1, pf, y

def nights(df, P1, PF, nz):
    idx, p1 = P1['wf']; _, pf = PF['wf']; t = df.loc[idx]; out = []
    for dd in sorted(t.pt_date.unique()):
        m = (t.pt_date == dd).values; y = t.y.values[m].astype(float); n = int(m.sum()); k = int(nz.loc[t.index[m]].sum())
        r = dict(night=dd, n=n, n_nonzero=k, d_brier=round(brier(pf[m], y) - brier(p1[m], y), 6), d_ll=round(ll(pf[m], y) - ll(p1[m], y), 6))
        r['evaluable'] = bool(n >= 30 and k >= 5); out.append(r)
    ev = [r for r in out if r['evaluable']]
    return dict(per_night=out, evaluable=len(ev), won_brier=sum(r['d_brier'] < 0 for r in ev), won_both=sum(r['d_brier'] < 0 and r['d_ll'] < 0 for r in ev))

def run_dataset(name, df, mode, kinds, fams, B1cache, results, store_bands=True):
    for kind, sub in kinds:  # sub: dataframe slice (already reset index preserved)
        sub = sub.copy()
        key = (name, kind)
        if key not in B1cache: B1cache[key] = run_preds(sub, [], mode)
        P1 = B1cache[key]
        for fam in fams:
            X = fam_cols(kind, fam, sub) if kind in ('prop', 'side', 'total') else None
            if X is None: continue
            cols = []
            for j, v in enumerate(X): c = f'_x{j}'; sub[c] = v; cols.append(c)
            nz = pd.Series((np.abs(np.column_stack(X)) > 1e-12).any(axis=1), index=sub.index)
            t0 = time.time()
            PF = run_preds(sub, cols, mode)
            tid = f'{name}|{kind}|{fam}'
            rec = dict(id=tid, dataset=name, kind=kind, factor=fam, cols=len(cols), n_rows=int(len(sub)), n_nonzero_rows=int(nz.sum()), coef_all=[round(float(w), 4) for w in PF['coef_all']] if PF['coef_all'] is not None else None)
            res = {}
            for k in ('fixed', 'wf', 'fwd'):
                c = compare(sub, P1, PF, k, nz)
                if c is None: res[k] = None; continue
                r, t, p1, pf, y = c; res[k] = r
                if k == 'wf' and store_bands:
                    r['bands_b1'] = bands(p1, y); r['bands_factor'] = bands(pf, y)
            rec.update(res); rec['nights'] = nights(sub, P1, PF, nz) if len(PF['wf'][0]) else None
            fc = PF['coef_fixed']
            rec['coef_fixed'] = [round(float(w), 4) for w in fc] if fc is not None else None
            results.append(rec)
            print(f"{tid:44s} nz={rec['n_nonzero_rows']:6d} WF dB={res['wf']['boot']['d_brier'] if res['wf'] and 'boot' in res['wf'] else None} p={round(res['wf'].get('p', 1), 4) if res['wf'] else None} ({time.time()-t0:.1f}s)", flush=True)

def holm(tests, key='p'):
    ps = sorted([(t[key], i) for i, t in enumerate(tests) if t.get(key) is not None])
    m = len(ps); run = 0.0; out = {}
    for j, (p, i) in enumerate(ps):
        run = max(run, min(1.0, (m - j) * p)); out[i] = run
    return out

if __name__ == '__main__':
    data = pd.read_pickle(f'{D}/scratch_p4_datasets.pkl')
    B1c, results = {}, []
    t0 = time.time()
    run_dataset('nba_props', data['nba_props'], 'dated', [('prop', data['nba_props'].reset_index(drop=True))], FAMS, B1c, results)
    run_dataset('nhl_props', data['nhl_props'], 'dated', [('prop', data['nhl_props'].reset_index(drop=True))], FAMS, B1c, results)
    for lg in ('nba', 'nhl'):
        d = data[f'{lg}_games']
        run_dataset(f'{lg}_games', d, 'dated', [('side', d[d.kind == 'side'].reset_index(drop=True)), ('total', d[d.kind == 'total'].reset_index(drop=True))], FAMS, B1c, results)
    nc = data['ncaab']; NF = [f for f in FAMS if f not in ('travel', 'tz_cross')]
    cur = nc[(nc.season == 2027) & (nc.pt_date >= '2026-11-15')]
    run_dataset('ncaab_2027', cur, 'dated', [('side', cur[cur.kind == 'side'].reset_index(drop=True)), ('total', cur[cur.kind == 'total'].reset_index(drop=True))], NF, B1c, results)
    hist = nc[nc.season.isin([2024, 2025, 2026]) & (nc.pt_date.str[5:7].isin(['11', '12', '01', '02', '03', '04']))]
    run_dataset('ncaab_hist', hist, 'hist', [('side', hist[hist.kind == 'side'].reset_index(drop=True)), ('total', hist[hist.kind == 'total'].reset_index(drop=True))], NF, B1c, results)
    # Holm across all tests on WF p (and fixed p for information)
    wf = [dict(p=(r['wf'] or {}).get('p')) for r in results]; hw = holm(wf)
    fx = [dict(p=(r['fixed'] or {}).get('p')) for r in results]; hf = holm(fx)
    for i, r in enumerate(results): r['holm_wf'] = hw.get(i); r['holm_fixed'] = hf.get(i)
    json.dump(dict(generated=time.strftime('%Y-%m-%d %H:%M:%S'), n_tests=len(results), tests=results), open(f'{D}/phase4_raw_results.json', 'w'), default=str)
    print('done', len(results), 'tests', round(time.time() - t0), 's')
