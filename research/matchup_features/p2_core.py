"""Phase-2 shared evaluation: B0 raw, B1 = logistic recal of logit(model_prob) fit on training rows only, feature models add
columns to B1. Fixed split (train <= Nov 30, test Dec 1-7) + expanding daily walk-forward (>= 4 earlier days).
Game-clustered bootstrap (1000) of delta vs B1 (negative = better). Bands of each model's own prediction."""
import numpy as np, pandas as pd
EPS = 1e-4
BANDS = [(0, .4), (.4, .5), (.5, .55), (.55, .6), (.6, .65), (.65, .7), (.7, .75), (.75, .8), (.8, 1.01)]

def prep(df):
    df = df[df.model_prob.notna()].copy()
    df['p0'] = df.model_prob.clip(EPS, 1 - EPS); df['lp'] = np.log(df.p0 / (1 - df.p0))
    df['sgn'] = np.where(df.selection == 'over', 1.0, -1.0)
    return df

def fit(X, y, l2=1.0):
    w = np.zeros(X.shape[1])
    for _ in range(60):
        p = 1 / (1 + np.exp(-X @ w)); W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + l2 * np.eye(X.shape[1]); H[0, 0] -= l2
        g = X.T @ (y - p) - l2 * w; g[0] += l2 * w[0]
        st = np.linalg.solve(H, g); w += st
        if np.abs(st).max() < 1e-8: break
    return w

def design(d, cols): return np.column_stack([np.ones(len(d)), d.lp.values] + [d[c].values.astype(float) for c in cols])
def predict(tr, te, cols):
    w = fit(design(tr, cols), tr.y.values.astype(float)); return 1 / (1 + np.exp(-design(te, cols) @ w)), w
def brier(p, y): return float(np.mean((p - y) ** 2))
def ll(p, y): p = np.clip(p, EPS, 1 - EPS); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def bands(p, y):
    o = []
    for lo, hi in BANDS:
        m = (p >= lo) & (p < hi)
        if m.sum(): o.append(dict(band=f'{lo:.2f}-{min(hi,1):.2f}', n=int(m.sum()), mean_p=round(float(p[m].mean()), 4), hit=round(float(y[m].mean()), 4)))
    return o
def boot(pa, pb, y, g, B=1000, seed=7):
    rng = np.random.default_rng(seed); ug = np.unique(g); idx = [np.where(g == u)[0] for u in ug]
    db = (pb - y) ** 2 - (pa - y) ** 2
    L = lambda p: -(y * np.log(np.clip(p, EPS, 1)) + (1 - y) * np.log(np.clip(1 - p, EPS, 1)))
    dl = L(pb) - L(pa); bs, ls = [], []
    for _ in range(B):
        ii = np.concatenate([idx[k] for k in rng.integers(0, len(ug), len(ug))]); bs.append(db[ii].mean()); ls.append(dl[ii].mean())
    r5 = lambda v: round(float(v), 5)
    return dict(d_brier=r5(db.mean()), brier_ci=[r5(np.percentile(bs, 2.5)), r5(np.percentile(bs, 97.5))],
                d_ll=r5(dl.mean()), ll_ci=[r5(np.percentile(ls, 2.5)), r5(np.percentile(ls, 97.5))])

def summarize(P, y, g, raw, extra_masks=None, ref=None):
    m6075 = (raw >= .6) & (raw < .75); out = {}
    for k, p in P.items():
        r = dict(brier=round(brier(p, y), 5), logloss=round(ll(p, y), 5), bands=bands(p, y),
                 raw60_75=dict(n=int(m6075.sum()), hit=round(float(y[m6075].mean()), 4), mean_p=round(float(p[m6075].mean()), 4)))
        for nm, mk in (extra_masks or {}).items():
            if mk.sum(): r[nm] = dict(n=int(mk.sum()), hit=round(float(y[mk].mean()), 4), mean_p=round(float(p[mk].mean()), 4), brier=round(brier(p[mk], y[mk]), 5))
        if k not in ('B1_recal',): r['vs_B1'] = boot(P['B1_recal'], p, y, g)
        if ref and ref in P and k not in ('B0_raw', 'B1_recal', ref): r['vs_' + ref] = boot(P[ref], p, y, g)
        out[k] = r
    return out

def run(df, sets, masks_fn=None, ref=None):
    """sets: {name: [cols]} (B1_recal added automatically). masks_fn(te_df)-> {name: bool array} for slice reporting."""
    sets = {'B1_recal': [], **sets}; res = {}
    tr = df[df.pt_date <= '2026-11-30']; te = df[df.pt_date >= '2026-12-01']
    P = {'B0_raw': te.p0.values}; coefs = {}
    for k, c in sets.items():
        P[k], w = predict(tr, te, c); coefs[k] = dict(zip(['icpt', 'logit_model'] + c, [round(float(v), 4) for v in w]))
    y = te.y.values.astype(float)
    res['fixed'] = dict(n_train=int(len(tr)), n_test=int(len(te)), games_test=int(te.event_id.nunique()), coef=coefs,
                        models=summarize(P, y, te.event_id.values, te.p0.values, masks_fn(te) if masks_fn else None, ref))
    days = sorted(df.pt_date.unique()); parts = {k: [] for k in ['B0_raw'] + list(sets)}; tes = []
    for i, dd in enumerate(days):
        if i < 4: continue
        tr = df[df.pt_date < dd]; te = df[df.pt_date == dd]
        if te.empty: continue
        parts['B0_raw'].append(te.p0.values)
        for k, c in sets.items(): parts[k].append(predict(tr, te, c)[0])
        tes.append(te)
    te = pd.concat(tes); P = {k: np.concatenate(v) for k, v in parts.items()}
    res['walk_forward'] = dict(test_days=f'{days[4]}..{days[-1]}', n_test=int(len(te)), games_test=int(te.event_id.nunique()),
                               models=summarize(P, te.y.values.astype(float), te.event_id.values, te.p0.values, masks_fn(te) if masks_fn else None, ref))
    return res

def table(res):
    lines = []
    for blk in ('fixed', 'walk_forward'):
        r = res[blk]; lines.append(f"{blk}: n_test={r['n_test']} games={r['games_test']}" + (f" n_train={r['n_train']}" if 'n_train' in r else ''))
        for k, m in r['models'].items():
            v = m.get('vs_B1'); s = f"  {k:16s} Brier {m['brier']:.5f} LL {m['logloss']:.5f} raw60-75 n={m['raw60_75']['n']} hit {m['raw60_75']['hit']:.4f} pred {m['raw60_75']['mean_p']:.4f}"
            if v: s += f" | dB {v['d_brier']:+.5f} [{v['brier_ci'][0]:+.5f},{v['brier_ci'][1]:+.5f}] dLL {v['d_ll']:+.5f} [{v['ll_ci'][0]:+.5f},{v['ll_ci'][1]:+.5f}]"
            for kk, vv in m.items():
                if kk.startswith('vs_') and kk != 'vs_B1': s += f" | {kk} dB {vv['d_brier']:+.5f} [{vv['brier_ci'][0]:+.5f},{vv['brier_ci'][1]:+.5f}] dLL {vv['d_ll']:+.5f} [{vv['ll_ci'][0]:+.5f},{vv['ll_ci'][1]:+.5f}]"
            lines.append(s)
        if 'coef' in r: lines += [f"  coef {k}: {c}" for k, c in r['coef'].items() if k != 'B1_recal']
    return '\n'.join(lines)
