"""Parlay lab R2 (research/parlays/PREREG_R2.md). python3 -m parlay_lab.r2"""
import json, time
import numpy as np
import pandas as pd
from scipy.special import logit, expit
from sklearn.linear_model import LogisticRegression
from edge_lab.stats import clustered, bh
from .data import ROOT, CACHE, SEED
from .calib import loss, topk

OUT = ROOT/'research/parlays'
L = lambda p: logit(np.clip(np.asarray(p, float), 1e-6, 1-1e-6))


def _fit(X, y):
    if len(y) < 30 or len(np.unique(y)) < 2:
        return None
    m = LogisticRegression(C=1e6, max_iter=500).fit(X, y)
    return np.r_[m.intercept_, m.coef_[0]]


def _pred(w, X):
    return np.full(len(X), np.nan) if w is None else expit(w[0] + X @ w[1:])


def walk(d, feats, strict=False, out='cal'):
    """Expanding walk-forward per sport x market (pooled fallback n<500); training strictly before block."""
    d = d.copy(); d[out] = np.nan
    X = feats(d); y = d.y.to_numpy()
    key = d.season if strict else d.block_start
    for block in np.sort(key.unique()):
        te = (key == block).to_numpy()
        trm = (d.season < block).to_numpy() if strict else (d.date < block).to_numpy()
        if trm.sum() < 30:
            continue
        pooled = _fit(X[trm], y[trm])
        for (s, m), ix in d[te].groupby(['sport', 'market']).groups.items():
            cell = trm & (d.sport == s).to_numpy() & (d.market == m).to_numpy()
            w = _fit(X[cell], y[cell]) if cell.sum() >= 500 else pooled
            pos = d.index.get_indexer(ix)
            d.iloc[pos, d.columns.get_loc(out)] = _pred(w, X[pos])
    return d


def side_feats(d):
    return np.c_[L(d.p), (d.side == 'over').astype(float)]


def ci(v, cl):
    r = clustered(np.asarray(v, float), np.asarray(cl).astype(str), 9999, SEED)
    r['n'] = int(len(v)); r['clusters'] = int(len(np.unique(cl))); r['underpowered'] = r['clusters'] < 30
    return r


def medians():
    rows = []
    for f in sorted((ROOT/'data/projection_cache').glob('*_scored.pkl')):
        x = pd.read_pickle(f)
        if 'over_decimal' not in x:
            continue
        x = x[['event_id', 'market', 'pid', 'line', 'over_decimal', 'under_decimal']].copy(); x['pid'] = x.pid.astype(str)
        rows.append(x)
    m = pd.concat(rows).drop_duplicates(['event_id', 'market', 'pid', 'line'])
    return m


def attach_median(d, med):
    d = d.merge(med, on=['event_id', 'market', 'pid', 'line'], how='left')
    d['med_dec'] = np.where(d.side == 'over', d.over_decimal, d.under_decimal)
    return d.drop(columns=['over_decimal', 'under_decimal'])


def score_block(d, cols, base, period):
    x = d[d.season >= 2025] if period == '2025+' else d
    x = x.dropna(subset=cols + [base])
    res = {}
    for c in cols:
        r = {}
        for metric in ['brier', 'logloss']:
            diff = loss(x[c], x.y, metric) - loss(x[base], x.y, metric)
            r[metric] = ci(diff, x.slate); neg = ci(-diff, x.slate); r[metric]['p_improve'] = neg['p']
        for k in [10, 12, 16]:
            a = topk(x, c, k).set_index('slate').hit; b = topk(x, base, k).set_index('slate').hit
            j = a.index.intersection(b.index)
            r[f'top{k}'] = ci((a[j] - b[j]).to_numpy(), j.to_numpy()) if len(j) else None
        res[c] = r
    return res


def tickets(d, col, k, per_slate=3, allow_longshot=False):
    rows = []
    x = d.dropna(subset=[col, 'med_dec']).sort_values(col, ascending=False, kind='stable')
    x = x.drop_duplicates(['slate', 'pid'])
    for slate, g in x.groupby('slate', sort=False):
        g = g.drop_duplicates('game')  # <=1 leg per game
        for t in range(per_slate):
            leg = g.iloc[t*k:(t+1)*k]
            if len(leg) < k:
                break
            from engine.leg_floor import check_slip
            if check_slip([dict(r, model_probability=r[col]) for r in leg.to_dict('records')],
                          'kalshi',allow_longshot=allow_longshot): continue
            rows.append(dict(slate=slate, season=int(leg.season.iloc[0]), pred=float(np.prod(leg[col])),
                             hit=int(leg.y.all()), dec=float(np.prod(leg.med_dec))))
    return pd.DataFrame(rows)


def main():
    t0 = time.time(); tests = []; R = {}
    med = medians()
    wf = pd.read_pickle(CACHE/'wf.pkl')
    main_ = attach_median(wf[wf.kind == 'MAIN'].reset_index(drop=True), med)
    alt = wf[wf.kind == 'ALT'].reset_index(drop=True)
    print('H5', flush=True)
    m5 = walk(main_, side_feats, out='pside')
    m5s = walk(main_, side_feats, strict=True, out='pside_strict')
    m5['pside_strict'] = m5s.pside_strict.to_numpy()
    R['H5'] = {}
    for period in ['all', '2025+']:
        R['H5'][period] = dict(vs_raw=score_block(m5, ['pside', 'pside_strict', 'platt'], 'p', period),
                              vs_platt=score_block(m5, ['pside'], 'platt', period))
    for sport in ['nba', 'nfl', 'nhl', 'pooled']:
        x = m5 if sport == 'pooled' else m5[m5.sport == sport]
        s = score_block(x, ['pside'], 'p', '2025+')['pside']
        tk = [s[f'top{k}'] for k in (10, 12, 16)]
        point = s['brier']['roi'] < 0 and s['brier']['ci'][1] < 0 and all(t is None or t['roi'] >= -.01 for t in tk)
        R['H5'].setdefault('gates', {})[sport] = dict(score=s, point_gate=bool(point))
        tests.append(dict(id=f'H5:{sport}', p=s['brier']['p_improve'] if point else 1.0))
    print('H6', flush=True)
    R['H6'] = []
    u = m5[(m5.side == 'under') & m5.modal.astype(bool)].dropna(subset=['med_dec'])
    for label, flt in [('blanket', lambda z: z), ('side_cal_edge', lambda z: z[z.pside * z.med_dec > 1.02])]:
        for period in ['all', '2025+']:
            z0 = flt(u.dropna(subset=['pside']) if label != 'blanket' else u)
            z0 = z0[z0.season >= 2025] if period == '2025+' else z0
            for (s, m), z in list(z0.groupby(['sport', 'market'])) + [((s, 'ALL'), g) for s, g in z0.groupby('sport')]:
                r = ci(z.y * z.med_dec - 1, z.game); r.update(rule=label, period=period, sport=s, market=m,
                                                         hit=float(z.y.mean()), p_mkt=float(z.p.mean()))
                R['H6'].append(r); tests.append(dict(id=f'H6:{label}:{s}:{m}:{period}', p=r['p'], lo=r['ci'][0]))
    print('H7', flush=True)
    mainline = wf[(wf.kind == 'MAIN') & (wf.side == 'over')].set_index('contract').line
    alt['main_line'] = alt.contract.map(mainline)
    alt['p_main_side'] = np.where(alt.side == 'over', alt.market_p, 1 - alt.market_p)
    alt['dist'] = (alt.line - alt.main_line).abs() / (alt.main_line.abs() + 1)
    def alt_feats(d):
        return np.c_[L(d.p), L(d.p_main_side), d.dist.to_numpy()]
    a7 = walk(alt, alt_feats, out='strike')
    R['H7'] = {}
    for period in ['all', '2025+']:
        R['H7'][period] = dict(vs_raw=score_block(a7, ['strike', 'platt'], 'p', period),
                              vs_platt=score_block(a7, ['strike'], 'platt', period))
    for sport in ['nba', 'nfl', 'nhl', 'pooled']:
        x = a7 if sport == 'pooled' else a7[a7.sport == sport]
        s = score_block(x, ['strike'], 'platt', '2025+')['strike']
        tk = [s[f'top{k}'] for k in (10, 12, 16)]
        point = s['brier']['roi'] < 0 and s['brier']['ci'][1] < 0 and all(t is None or t['roi'] >= -.01 for t in tk)
        R['H7'].setdefault('gates', {})[sport] = dict(score=s, point_gate=bool(point))
        tests.append(dict(id=f'H7:{sport}', p=s['brier']['p_improve'] if point else 1.0))
    # bucket calibration of strike calibrator, 2025+
    R['H7']['buckets_2025'] = []
    z = a7[(a7.season >= 2025)].dropna(subset=['strike'])
    z = z.assign(b=pd.cut(z.strike, [.6, .7, .8, .85, .9, .95, 1.0001], right=False))
    for (s, b), g in z.groupby(['sport', 'b'], observed=True):
        r = ci(g.y - g.strike, g.game); r.update(sport=s, bucket=str(b), mean_p=float(g.strike.mean()), hit=float(g.y.mean()),
                                               raw_p=float(g.p.mean())); R['H7']['buckets_2025'].append(r)
    # artifact: fit on all data through 2026-10-20
    art = dict(version='parlay_alt_calib_v1', features=['logit p_dmkt', 'logit p_main_side', '|alt-main|/(|main|+1)'],
               fit_through='2026-10-20', markets={})
    Xa = alt_feats(alt); ya = alt.y.to_numpy()
    for (s, m), ix in alt.groupby(['sport', 'market']).groups.items():
        pos = alt.index.get_indexer(ix); w = _fit(Xa[pos], ya[pos])
        art['markets'][f'{s}:{m}'] = dict(coef=None if w is None else w.tolist(), n=int(len(pos)),
                                          gate_passed=None)
    print('H8', flush=True)
    c2 = pd.read_pickle(CACHE/'c2.pkl'); c2 = c2[0] if isinstance(c2, tuple) else c2
    c2 = attach_median(c2[c2.kind == 'MAIN'].reset_index(drop=True), med)
    R['H8'] = []
    edges = [0, .03, .06, .10, .20, 1.0001]
    for qname, qcol in [('C2_raw', 'c2'), ('C2_platt', 'platt')]:
        z0 = c2.dropna(subset=[qcol]).copy(); z0['gap'] = z0[qcol] - z0.p
        z0 = z0[z0.gap >= 0]; z0['b'] = pd.cut(z0.gap, edges, right=False)
        for period in ['all', '2025+']:
            zp = z0[z0.season >= 2025] if period == '2025+' else z0
            for b, g in zp.groupby('b', observed=True):
                r = ci(g.y - g.p, g.game); r.update(q=qname, period=period, bucket=str(b), n=int(len(g)),
                                                   mean_p=float(g.p.mean()), mean_q=float(g[qcol].mean()), hit=float(g.y.mean()))
                gg = g.dropna(subset=['med_dec']); r['roi'] = ci(gg.y * gg.med_dec - 1, gg.game) if len(gg) else None
                r['hit_minus_q'] = ci(g.y - g[qcol], g.game)
                R['H8'].append(r); tests.append(dict(id=f'H8:{qname}:{b}:{period}', p=r['p'],
                                                     lo=r['roi']['ci'][0] if r['roi'] else None))
        ns = z0[(z0.p.between(.45, .55)) & (z0[qcol] >= .65)]
        R.setdefault('H8_north_star', {})[qname] = dict(n=int(len(ns)), games=int(ns.game.nunique()),
                                                         hit=float(ns.y.mean()) if len(ns) else None,
                                                         mean_q=float(ns[qcol].mean()) if len(ns) else None)
    print('H9', flush=True)
    R['H9'] = []
    for name, col in [('C2_symmetric_platt', 'platt'), ('C2_side_aware', 'pside')]:
        for k in [10, 12, 16]:
            t = tickets(m5, col, k)
            for period in ['all', '2025+']:
                tp = t[t.season >= 2025] if period == '2025+' else t
                if not len(tp):
                    continue
                R['H9'].append(dict(rule=name, k=k, period=period, tickets=int(len(tp)), hits=int(tp.hit.sum()),
                                    predicted=float(tp.pred.sum()), ratio=float(tp.hit.sum() / tp.pred.sum()),
                                    roi=ci(tp.hit * tp.dec - 1, tp.slate)))
    q = bh([t['p'] for t in tests])
    for t, qq in zip(tests, q):
        t['q'] = qq
    R['tests'] = tests
    R['survivors'] = [t['id'] for t in tests if t['q'] <= .1 and (t.get('lo') is None or t['lo'] > 0)]
    R['q_only'] = [t['id'] for t in tests if t['q'] <= .1]
    for k, v in R['H7']['gates'].items():
        pass
    passed = {s for s in ['nba', 'nfl', 'nhl'] if R['H7']['gates'][s]['point_gate'] and next(t['q'] for t in tests if t['id'] == f'H7:{s}') <= .1}
    for key, v in art['markets'].items():
        v['gate_passed'] = key.split(':')[0] in passed
    (ROOT/'data/parlay_alt_calib_v1.json').write_text(json.dumps(art, indent=1))
    # side-aware MAIN artifact
    side_art = dict(version='parlay_side_calib_v1', features=['logit p_mkt_side', '1{over}'], fit_through='2026-10-20', markets={})
    Xm = side_feats(main_); ym = main_.y.to_numpy()
    s5 = {s for s in ['nba', 'nfl', 'nhl'] if R['H5']['gates'][s]['point_gate'] and next(t['q'] for t in tests if t['id'] == f'H5:{s}') <= .1}
    for (s, m), ix in main_.groupby(['sport', 'market']).groups.items():
        pos = main_.index.get_indexer(ix); w = _fit(Xm[pos], ym[pos])
        side_art['markets'][f'{s}:{m}'] = dict(coef=None if w is None else w.tolist(), n=int(len(pos)), gate_passed=s in s5)
    (ROOT/'data/parlay_side_calib_v1.json').write_text(json.dumps(side_art, indent=1))
    R['runtime_min'] = (time.time() - t0) / 60
    (OUT/'results_r2.json').write_text(json.dumps(R, indent=1, default=float))
    print('DONE', R['runtime_min'], 'survivors', R['survivors'], flush=True)


if __name__ == '__main__':
    main()
