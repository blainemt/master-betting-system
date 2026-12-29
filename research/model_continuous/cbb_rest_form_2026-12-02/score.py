"""Scoring per PREREG.md (committed 4996084c1 before this was run). Paper only."""
import json, sys, warnings
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from common import *
warnings.filterwarnings('ignore')
SEED, NB = 20261203, 2000
split = json.load(open('sample_split.json'))
x, info = sample_frame()
cut = split['first_test_date']
assert x.game_day.min() == split['first_date'] and (x.game_day < cut).sum() == split['n_train'] and (x.game_day >= cut).sum() == split['n_test']
x['y'] = (x.home_score > x.away_score).astype(float)
x['mrg'] = x.home_score - x.away_score
x['neutral'] = x.neutral.astype(float)
tr0 = x.game_day < cut
b0 = float((x.loc[tr0, 'raw_margin'] * x.loc[tr0, 'mrg']).sum() / (x.loc[tr0, 'raw_margin'] ** 2).sum())
x = add_form(x, b0)
assert x.form_diff.notna().all()
tr, te = x[x.game_day < cut].reset_index(drop=True), x[x.game_day >= cut].reset_index(drop=True)
BASE = ['raw_margin', 'neutral']
GROUPS = {'rest': ['rest_diff', 'short_diff'], 'form': ['form_diff'], 'travel': ['travel_diff']}
SPECS = {'M0': BASE, 'M_all': BASE + sum(GROUPS.values(), []), **{f'M_{k}': BASE + v for k, v in GROUPS.items()}}
Cs, As = [0.01, 0.1, 1, 10], [1, 10, 100, 1000]
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def br(p, y): return (p - y) ** 2

def stdz(cols):
    mu, sd = tr[cols].mean(), tr[cols].std()
    return mu, sd
def sel_val(cols):
    dates = sorted(tr.game_day.unique()); vcut = dates[int(np.floor(0.8 * len(dates)))]
    a, b = tr[tr.game_day < vcut], tr[tr.game_day >= vcut]
    mu, sd = stdz(cols); Xa, Xb = ((a[cols] - mu) / sd).values, ((b[cols] - mu) / sd).values
    bc = min(Cs, key=lambda C: ll(LogisticRegression(C=C, max_iter=1000).fit(Xa, a.y).predict_proba(Xb)[:, 1], b.y.values).mean())
    ba = min(As, key=lambda al: ((Ridge(alpha=al).fit(Xa, a.mrg).predict(Xb) - b.mrg.values) ** 2).mean())
    return bc, ba
fits, preds = {}, {}
for name, cols in SPECS.items():
    C, al = sel_val(cols); mu, sd = stdz(cols)
    Xt, Xe = ((tr[cols] - mu) / sd).values, ((te[cols] - mu) / sd).values
    lg = LogisticRegression(C=C, max_iter=1000).fit(Xt, tr.y); rg = Ridge(alpha=al).fit(Xt, tr.mrg)
    fits[name] = dict(cols=cols, C=C, alpha=al, mu=mu, sd=sd, lg=lg, rg=rg)
    preds[name] = dict(p=lg.predict_proba(Xe)[:, 1], m=rg.predict(Xe))
y, mg = te.y.values, te.mrg.values
rng = np.random.default_rng(SEED)
idx = rng.integers(0, len(te), size=(NB, len(te)))
def boot(v): return np.array([v[i].mean() for i in idx])
def ci(a): return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]
res = dict(info=info, split=split, b0=b0, n_train=len(tr), n_test=len(te), n_test_dates=int(te.game_day.nunique()),
           test_home_win_rate=float(y.mean()), train_home_win_rate=float(tr.y.mean()), chosen={n: dict(C=f['C'], alpha=f['alpha']) for n, f in fits.items()}, metrics={}, deltas={})
for n, p in preds.items():
    res['metrics'][n] = dict(brier=float(br(p['p'], y).mean()), logloss=float(ll(p['p'], y).mean()), margin_rmse=float(np.sqrt(((p['m'] - mg) ** 2).mean())))
dist = {}
for n in ['M_all', 'M_rest', 'M_form', 'M_travel']:
    d = {}
    dB = br(preds[n]['p'], y) - br(preds['M0']['p'], y); dL = ll(preds[n]['p'], y) - ll(preds['M0']['p'], y)
    dM = (preds[n]['m'] - mg) ** 2 - (preds['M0']['m'] - mg) ** 2
    for k, v in (('brier', dB), ('logloss', dL)):
        d[k] = dict(effect=float(v.mean()), ci=ci(boot(v)))
    # margin RMSE delta: sqrt of bootstrap MSE difference
    mse0 = (preds['M0']['m'] - mg) ** 2; mse1 = (preds[n]['m'] - mg) ** 2
    bs = np.array([np.sqrt(mse1[i].mean()) - np.sqrt(mse0[i].mean()) for i in idx])
    d['margin_rmse'] = dict(effect=float(np.sqrt(mse1.mean()) - np.sqrt(mse0.mean())), ci=ci(bs))
    res['deltas'][n] = d
# coefficients (M_all) with train bootstrap
f = fits['M_all']; cols = f['cols']
Xt = ((tr[cols] - f['mu']) / f['sd']).values
rb = np.random.default_rng(SEED + 1)
cl, cm = [], []
for _ in range(NB):
    i = rb.integers(0, len(tr), len(tr))
    cl.append(LogisticRegression(C=f['C'], max_iter=1000).fit(Xt[i], tr.y.values[i]).coef_[0])
    cm.append(Ridge(alpha=f['alpha']).fit(Xt[i], tr.mrg.values[i]).coef_)
cl, cm = np.array(cl), np.array(cm)
coefs = []
for j, c in enumerate(cols):
    sd = float(f['sd'][c])
    for tgt, est, bs in (('logit_homewin', f['lg'].coef_[0][j], cl[:, j]), ('margin_pts', f['rg'].coef_[j], cm[:, j])):
        lo, hi = ci(bs)
        coefs.append(dict(target=tgt, feature=c, coef_per_sd=float(est), ci_lo_per_sd=lo, ci_hi_per_sd=hi, sd=sd,
                          coef_per_unit=float(est / sd), ci_lo_per_unit=lo / sd, ci_hi_per_unit=hi / sd, excludes_zero=bool(lo > 0 or hi < 0)))
pd.DataFrame(coefs).to_csv('coefficients.csv', index=False)
res['coefs'] = coefs

# ---- Kalshi pre-tip asks (exposed diagnostic) ----
sc = pd.read_parquet(ROOT / 'research/cbb_track_2026-11-30/data/scored_contracts.parquet')
sc = sc[(sc.family == 'winner') & sc.phase.isin(['development', 'replay_2026'])].copy()
sc['game_id'] = sc.game_id.astype('int64'); sc['suffix'] = sc.ticker.str.split('-').str[-1]
te2 = te.assign(p_all=preds['M_all']['p'], p_0=preds['M0']['p'])
k = sc.merge(te2[['game_id', 'home_abbr', 'away_abbr', 'p_all', 'p_0', 'y', 'game_day']], on='game_id', how='inner', suffixes=('', '_g'))
k['home_side'] = k.suffix == k.home_abbr; k['away_side'] = k.suffix == k.away_abbr
k = k[(k.home_side | k.away_side) & (k.bid > 0) & (k.bid <= k.ask) & (k.ask < 1)].copy()
for c in ('p_all', 'p_0'): k[c] = np.where(k.home_side, k[c], 1 - k[c])
k['ys'] = np.where(k.home_side, k.y_g, 1 - k.y_g)
res['kalshi'] = dict(n_contracts=int(len(k)), n_games=int(k.game_id.nunique()), label_consistency=float((k.ys == k.y).mean()) if len(k) else None,
                     by_phase=k.groupby('phase').agg(n=('y', 'size'), g=('game_id', 'nunique')).to_dict('index') if len(k) else {})
if len(k) == 0:
    res['kalshi']['status'] = 'edge vs Kalshi price: not measurable, n_ask=0'
else:
    gid = k.game_id.values; ug, inv = np.unique(gid, return_inverse=True)
    rk = np.random.default_rng(SEED + 2)
    gi = rk.integers(0, len(ug), size=(NB, len(ug)))
    def gboot(v):
        s = np.bincount(inv, weights=v, minlength=len(ug)); c = np.bincount(inv, minlength=len(ug))
        return np.array([s[i].sum() / c[i].sum() for i in gi])
    yy = k.y.values
    res['kalshi']['mean_ask'] = float(k.ask.mean()); res['kalshi']['mean_p_all'] = float(k.p_all.mean()); res['kalshi']['hit'] = float(yy.mean())
    res['kalshi']['metrics'] = {}
    for nm, p in (('M_all', k.p_all.values), ('M0', k.p_0.values)):
        for ref, q in (('ask', k.ask.values), ('mid', k.mid.values)):
            for mname, fn in (('brier', br), ('logloss', ll)):
                v = fn(p, yy) - fn(q, yy)
                res['kalshi']['metrics'][f'{nm}_minus_{ref}_{mname}'] = dict(effect=float(v.mean()), ci=ci(gboot(v)))
    v = br(k.p_all.values, yy) - br(k.p_0.values, yy); res['kalshi']['metrics']['M_all_minus_M0_brier'] = dict(effect=float(v.mean()), ci=ci(gboot(v)))
    for ph, d in k.groupby('phase'):
        res['kalshi'].setdefault('phase_desc', {})[ph] = dict(n=int(len(d)), games=int(d.game_id.nunique()),
            M_all_minus_ask_brier=float((br(d.p_all, d.y) - br(d.ask, d.y)).mean()), M0_minus_ask_brier=float((br(d.p_0, d.y) - br(d.ask, d.y)).mean()))
    res['kalshi']['status'] = 'exposed diagnostic: pre-tip candle asks exist for test games; model p not logged pre-tip, so held-out n_ask=0'

# ---- bookmaker close diagnostic (NOT Kalshi) ----
cl_ = pd.read_parquet(D / 'closing_lines.parquet')
cl_ = cl_[(cl_.phase == 'explicit_close') & cl_.home_spread.notna()].drop_duplicates('game_id')
b = te.assign(adj=preds['M_all']['m'] - preds['M0']['m']).merge(cl_[['game_id', 'home_spread']], on='game_id', how='inner')
b['r'] = b.mrg + b.home_spread
res['book'] = dict(n=int(len(b)), n_2026season=int((b.season == 2026).sum()), n_2027season=int((b.season == 2027).sum()))
if len(b) > 30:
    def slope(a, r): a = a - a.mean(); return float((a * (r - r.mean())).sum() / (a ** 2).sum())
    a_, r_ = b.adj.values, b.r.values
    rb2 = np.random.default_rng(SEED + 3); bs = []
    for _ in range(NB):
        i = rb2.integers(0, len(b), len(b)); bs.append(slope(a_[i], r_[i]))
    res['book'].update(slope=slope(a_, r_), ci=ci(np.array(bs)), mean_abs_adj=float(np.abs(a_).mean()), sd_adj=float(a_.std()))
json.dump(res, open('results.json', 'w'), indent=1, default=float)
print(json.dumps({k: v for k, v in res.items() if k not in ('coefs',)}, indent=1, default=float))
print(pd.DataFrame(coefs).round(4).to_string())
