"""Strict OOS test of NBA matchup features on top of the live model's Dabble prop probabilities.
Baselines: raw model_prob (B0) and a logistic recalibration of it fit on the training window (B1).
Feature models add direction-signed (over=+1, under=-1) features to logit(model_prob). All fitting uses only
training-window rows; all features are as-of (prior games only). Outputs results.json + printed tables."""
import json, numpy as np, pandas as pd
D = '/workspace/master-betting/research/matchup_features'
EPS = 1e-4
f = pd.read_pickle(f'{D}/scratch_features.pkl')
f = f[f.model_prob.notna()].copy()
f['p0'] = f.model_prob.clip(EPS, 1 - EPS)
f['lp'] = np.log(f.p0 / (1 - f.p0))
fill = {'dvp_log': 0, 'pace_log': 0, 'rest_days': 1, 'b2b': 0, 'three_in_four': 0, 'opp_b2b': 0, 'rest_adv': 0, 'travel_mi': 0, 'tz_shift': 0, 'altitude_visitor': 0}
f['has_feat'] = f.dvp_log.notna()
f = f.fillna(fill)
s = f.sgn
f['x_dvp'] = s * f.dvp_log * 10          # per 10% change in allowed rate
f['x_pace'] = s * f.pace_log * 100       # per 1% pace
f['x_b2b'] = s * f.b2b
f['x_opp_b2b'] = s * f.opp_b2b
f['x_3in4'] = s * f.three_in_four
f['x_rest_adv'] = s * f.rest_adv.clip(-2, 2)
f['x_travel'] = s * f.travel_mi / 1000
f['x_tz'] = s * f.tz_shift
f['x_alt'] = s * f.altitude_visitor
SETS = {
    'B1_recal': [],
    'F_dvp': ['x_dvp'],
    'F_pace_rest': ['x_pace', 'x_b2b', 'x_opp_b2b', 'x_3in4', 'x_rest_adv', 'x_travel', 'x_tz', 'x_alt'],
    'F_pace_only': ['x_pace'],
    'F_rest_only': ['x_b2b', 'x_opp_b2b', 'x_3in4', 'x_rest_adv', 'x_travel', 'x_tz', 'x_alt'],
    'F_all': ['x_dvp', 'x_pace', 'x_b2b', 'x_opp_b2b', 'x_3in4', 'x_rest_adv', 'x_travel', 'x_tz', 'x_alt'],
}

def fit(X, y, l2=1.0):
    w = np.zeros(X.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ w)); W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + l2 * np.eye(X.shape[1]); H[0, 0] -= l2
        g = X.T @ (y - p) - l2 * w; g[0] += l2 * w[0]
        step = np.linalg.solve(H, g); w += step
        if np.abs(step).max() < 1e-8: break
    return w

def design(d, cols):
    return np.column_stack([np.ones(len(d)), d.lp.values] + [d[c].values for c in cols])

def predict(tr, te, cols):
    w = fit(design(tr, cols), tr.y.values.astype(float))
    return 1 / (1 + np.exp(-design(te, cols) @ w)), w

def brier(p, y): return float(np.mean((p - y) ** 2))
def ll(p, y): p = np.clip(p, EPS, 1 - EPS); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
BANDS = [(0, .4), (.4, .5), (.5, .55), (.55, .6), (.6, .65), (.65, .7), (.7, .75), (.75, .8), (.8, 1.01)]
def bands(p, y):
    out = []
    for lo, hi in BANDS:
        m = (p >= lo) & (p < hi)
        if m.sum(): out.append(dict(band=f'{lo:.2f}-{min(hi,1):.2f}', n=int(m.sum()), mean_p=round(float(p[m].mean()), 4), hit=round(float(y[m].mean()), 4), gap=round(float(y[m].mean() - p[m].mean()), 4)))
    return out

def boot_delta(pa, pb, y, games, B=1000, seed=7):
    """game-clustered bootstrap of (b - a) Brier and LL; negative = b better."""
    rng = np.random.default_rng(seed)
    ug = np.unique(games); idx = {g: np.where(games == g)[0] for g in ug}
    db = (pb - y) ** 2 - (pa - y) ** 2
    la = -(y * np.log(np.clip(pa, EPS, 1)) + (1 - y) * np.log(np.clip(1 - pa, EPS, 1)))
    lb = -(y * np.log(np.clip(pb, EPS, 1)) + (1 - y) * np.log(np.clip(1 - pb, EPS, 1)))
    dl = lb - la
    bs, ls = [], []
    for _ in range(B):
        ii = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])
        bs.append(db[ii].mean()); ls.append(dl[ii].mean())
    return dict(d_brier=round(float(db.mean()), 5), brier_ci=[round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5)],
                d_ll=round(float(dl.mean()), 5), ll_ci=[round(float(np.percentile(ls, 2.5)), 5), round(float(np.percentile(ls, 97.5)), 5)])

def evaluate(tr, te, label):
    y = te.y.values.astype(float); res = {'label': label, 'n_train': int(len(tr)), 'n_test': int(len(te)),
                                          'games_test': int(te.event_id.nunique()), 'models': {}}
    preds = {'B0_raw': te.p0.values}
    res['models']['B0_raw'] = {}
    for k, cols in SETS.items():
        preds[k], w = predict(tr, te, cols)
        res['models'][k] = {'coef': dict(zip(['icpt', 'logit_model'] + cols, [round(float(v), 4) for v in w]))}
    raw = te.p0.values; m6075 = (raw >= .6) & (raw < .75)
    for k, p in preds.items():
        r = res['models'][k]
        r.update(brier=round(brier(p, y), 5), logloss=round(ll(p, y), 5), bands=bands(p, y),
                 raw60_75=dict(n=int(m6075.sum()), hit=round(float(y[m6075].mean()), 4), mean_p=round(float(p[m6075].mean()), 4),
                               gap=round(float(y[m6075].mean() - p[m6075].mean()), 4)))
        if k != 'B1_recal':
            r['vs_B1'] = boot_delta(preds['B1_recal'], p, y, te.event_id.values)
    return res

if __name__ == '__main__':
    out = {}
    tr = f[f.pt_date <= '2026-11-30']; te = f[f.pt_date >= '2026-12-01']
    out['fixed_split'] = evaluate(tr, te, 'train Nov15-30 / test Dec1-7')
    # expanding walk-forward: each test day fit on all strictly earlier days (>= 4 training days)
    days = sorted(f.pt_date.unique()); parts = {k: [] for k in ['B0_raw'] + list(SETS)}; ys = []; gs = []; raws = []
    for i, dday in enumerate(days):
        if i < 4: continue
        tr = f[f.pt_date < dday]; te = f[f.pt_date == dday]
        parts['B0_raw'].append(te.p0.values)
        for k, cols in SETS.items(): parts[k].append(predict(tr, te, cols)[0])
        ys.append(te.y.values.astype(float)); gs.append(te.event_id.values); raws.append(te.p0.values)
    y = np.concatenate(ys); g = np.concatenate(gs); raw = np.concatenate(raws); m6075 = (raw >= .6) & (raw < .75)
    wf = {'label': f'expanding walk-forward, test days {days[4]}..{days[-1]}', 'n_test': int(len(y)), 'games_test': int(len(np.unique(g))), 'models': {}}
    P = {k: np.concatenate(v) for k, v in parts.items()}
    for k, p in P.items():
        wf['models'][k] = dict(brier=round(brier(p, y), 5), logloss=round(ll(p, y), 5), bands=bands(p, y),
                               raw60_75=dict(n=int(m6075.sum()), hit=round(float(y[m6075].mean()), 4), mean_p=round(float(p[m6075].mean()), 4), gap=round(float(y[m6075].mean() - p[m6075].mean()), 4)))
        if k != 'B1_recal': wf['models'][k]['vs_B1'] = boot_delta(P['B1_recal'], p, y, g)
    out['walk_forward'] = wf
    out['coverage'] = dict(rows=int(len(f)), with_features=int(f.has_feat.sum()))
    json.dump(out, open(f'{D}/results.json', 'w'), indent=1)
    for blk in ('fixed_split', 'walk_forward'):
        r = out[blk]; print('\n==', r['label'], 'n_test', r['n_test'], 'games', r['games_test'], 'n_train', r.get('n_train'))
        for k, m in r['models'].items():
            v = m.get('vs_B1', {})
            print(f"{k:12s} Brier {m['brier']:.5f} LL {m['logloss']:.5f} | raw60-75 n={m['raw60_75']['n']} hit {m['raw60_75']['hit']:.4f} pred {m['raw60_75']['mean_p']:.4f} gap {m['raw60_75']['gap']:+.4f} | vsB1 dBrier {v.get('d_brier','')} {v.get('brier_ci','')} dLL {v.get('d_ll','')} {v.get('ll_ci','')}")
            if 'coef' in m: print('   coef', m['coef'])
