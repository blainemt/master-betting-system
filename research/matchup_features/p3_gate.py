"""Phase 3 retrospective gate (Nov 15-Dec 7 data, already seen -> cannot satisfy the prospective rule; reported for G1/G2/G3).
Per term: expanding daily walk-forward (fit on earlier days only) of term vs B1; nightly fit_cal_blend-style gate on the term's
scope; pooled game-clustered CIs; Holm across the 4 terms; fixed split + bands via p2_core.run."""
import json, math, numpy as np, pandas as pd
from p2_core import predict, boot, brier, ll, bands, run, table
from p3_terms import TERMS
from p3_data import DATA
D = '/workspace/master-betting/research/matchup_features'
SCOPE = {'nba_form_ewm3': lambda x: np.ones(len(x), bool), 'nba_b2b': lambda x: np.ones(len(x), bool),
         'nhl_b2b_side': lambda x: np.ones(len(x), bool), 'nhl_points_under_cal': lambda x: (x.market == 'PROP:player_points').values}

def wf(x, cols):
    days = sorted(x.pt_date.unique()); pb, pt, idx = [], [], []
    for i, dd in enumerate(days):
        if i < 4: continue
        tr = x[x.pt_date < dd]; m = (x.pt_date == dd).values
        pb.append(predict(tr, x[m], [])[0]); pt.append(predict(tr, x[m], cols)[0]); idx.append(np.where(m)[0])
    idx = np.concatenate(idx); return idx, np.concatenate(pb), np.concatenate(pt)

def pval(est, ci):  # normal approx from 95% CI
    se = (ci[1] - ci[0]) / 3.92
    return 1.0 if se <= 0 else float(math.erfc(abs(est) / se / math.sqrt(2)))

if __name__ == '__main__':
    res = {}
    for term, fn in DATA.items():
        x = fn().reset_index(drop=True); X = TERMS[term](x); cols = list(X.columns)
        for c in cols: x[c] = X[c].values
        idx, pb, pt = wf(x, cols); xs = x.iloc[idx]; y = xs.y.values.astype(float); sc = SCOPE[term](xs)
        nights = []
        for dd, h in xs.assign(pb=pb, pt=pt)[sc].groupby('pt_date'):
            yy = h.y.values.astype(float); n = len(h)
            r = dict(night=dd, n=n, brier_b1=round(brier(h.pb.values, yy), 5), brier_term=round(brier(h.pt.values, yy), 5),
                     ll_b1=round(ll(h.pb.values, yy), 5), ll_term=round(ll(h.pt.values, yy), 5))
            r['gate'] = 'insufficient sample' if n < 30 else ('pass' if (r['brier_term'] < r['brier_b1'] and r['ll_term'] < r['ll_b1']) else 'fail')
            nights.append(r)
        ev = [r for r in nights if r['gate'] != 'insufficient sample']
        pooled = boot(pb[sc], pt[sc], y[sc], xs.event_id.values[sc])
        g1 = bool(ev) and all(r['gate'] == 'pass' for r in ev)
        res[term] = dict(cols=cols, wf_scope_n=int(sc.sum()), wf_games=int(xs.event_id[sc].nunique()), nights=nights,
                         evaluable=len(ev), passed=sum(r['gate'] == 'pass' for r in ev), G1_every_night=g1,
                         pooled=pooled, p_brier=pval(pooled['d_brier'], pooled['brier_ci']), p_ll=pval(pooled['d_ll'], pooled['ll_ci']),
                         G3_min7=len(ev) >= 7, bands_b1=bands(pb[sc], y[sc]), bands_term=bands(pt[sc], y[sc]))
        sets = {'TERM': cols}
        masks = None
        if term == 'nhl_b2b_side':
            masks = lambda t: {'b2b_over': ((t.b2b == 1) & (t.selection == 'over')).values, 'b2b_under': ((t.b2b == 1) & (t.selection == 'under')).values}
        if term == 'nhl_points_under_cal':
            masks = lambda t: {'points_under': ((t.market == 'PROP:player_points') & (t.selection == 'under')).values, 'points_over': ((t.market == 'PROP:player_points') & (t.selection == 'over')).values}
        if term == 'nba_b2b':
            masks = lambda t: {'team_b2b': (t.b2b == 1).values, 'opp_b2b': (t.opp_b2b == 1).values}
        res[term]['split'] = run(x, sets, masks)
        print(f"\n### {term}: WF scope n={res[term]['wf_scope_n']} G1 {res[term]['passed']}/{res[term]['evaluable']} -> {g1}; pooled {pooled}")
        print(table(res[term]['split']))
    # Holm across 4 terms on max(p_brier, p_ll) (both metrics must hold)
    ps = sorted([(max(v['p_brier'], v['p_ll']), k) for k, v in res.items()])
    m = len(ps); adj = {}; run_max = 0
    for i, (p, k) in enumerate(ps):
        run_max = max(run_max, min(1, (m - i) * p)); adj[k] = run_max
    for k, v in res.items():
        v['holm_p'] = round(adj[k], 5)
        v['G2_pooled_holm'] = bool(v['pooled']['brier_ci'][1] < 0 and v['pooled']['ll_ci'][1] < 0 and adj[k] < 0.05)
        v['retro_verdict'] = 'PASS-retro' if (v['G1_every_night'] and v['G2_pooled_holm'] and v['G3_min7']) else 'FAIL-retro'
        v['prospective'] = 'PENDING: needs games settled after prereg commit a7f990528 (Dec 8+)'
        print(k, 'G1', v['G1_every_night'], f"({v['passed']}/{v['evaluable']})", 'G2', v['G2_pooled_holm'], 'holm_p', v['holm_p'], 'G3', v['G3_min7'], '->', v['retro_verdict'])
    json.dump(res, open(f'{D}/phase3_gate.json', 'w'), indent=1, default=str)
