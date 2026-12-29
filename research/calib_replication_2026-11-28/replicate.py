#!/usr/bin/env python3
"""Model Researcher independent replication of Strategy Lab calibration claims (read-only; seed 20261128).
Forward-in-time validation only: expanding window (train nights < t, test night t, >=5 train nights) + chrono 70/30."""
import json, gzip, glob, os, math, sys
import numpy as np
from sklearn.linear_model import LogisticRegression
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine import alt_ladder as AL
EPS = 1e-3; rng = np.random.default_rng(20261128)
PARAMS = AL.load_params()
SL_W = {'nba': 0.13, 'nhl': 0.35, 'nfl': 0.0}

def lg(p): p = np.clip(p, EPS, 1-EPS); return np.log(p/(1-p))
def sg(z): return 1/(1+np.exp(-z))
def brier(p, y): return float(np.mean((p-y)**2))
def ll(p, y): p = np.clip(p, EPS, 1-EPS); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))

def load(both=False):
    rows = []
    for dd in sorted(glob.glob(f'{ROOT}/data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*')):
        fs = sorted(glob.glob(dd+'/leg_grades_*.json.gz'))
        if not fs: continue
        night = os.path.basename(dd); best = {}
        for l in json.load(gzip.open(fs[-1])):
            if l.get('grade') not in ('win','loss'): continue
            p, a = l.get('model_p'), l.get('ask')
            if p is None or a is None or not (0 < a < 1) or not (0 <= p <= 1): continue
            k = (l['ticker'], l['side']) if both else l['ticker']
            if k not in best or p > best[k]['p']:
                m = str(l.get('market'))
                best[k] = dict(night=night, sport=l['league'], market=m, fam='prop' if m.startswith('PROP') else 'game',
                               mt=l.get('market_type'), p=float(p), a=float(a), y=int(l['grade']=='win'))
        rows += list(best.values())
    return rows

def prod_p(r):
    cp = AL.cal_prob(r['p'], r['a'], r['sport'], r['market'], PARAMS)
    return r['a'] if cp is None else cp

def fit_w(p, a, y):
    ws = np.linspace(0, 1, 101); L = [ll(w*p+(1-w)*a, y) for w in ws]; return float(ws[int(np.argmin(L))])

def fit_stack(p, a, y):
    m = LogisticRegression(C=1e6, max_iter=3000).fit(np.c_[lg(p), lg(a)], y); return m
def slope_int(p, y):
    m = LogisticRegression(C=1e6, max_iter=3000).fit(lg(p)[:,None], y); return float(m.coef_[0,0]), float(m.intercept_[0])

def cap(p, a): return np.where(p >= 0.95, a, p)   # >=.95 treated as missing -> fall back to ask

def evaluate(rows, label, min_train=5, test_from=None):
    nights = sorted({r['night'] for r in rows})
    A = {k: np.array([r[k] for r in rows]) for k in ('p','a','y','night')}
    A['y'] = A['y'].astype(float)
    pred = {k: np.full(len(rows), np.nan) for k in ('raw','ask','sl_fixed','sl_fixed_cap','raw_cap','stack','shrink','prod','sl_vs_prod')}
    wfolds = []
    for i, nt in enumerate(nights):
        if i < min_train: continue
        te = A['night']==nt; tr = np.isin(A['night'], nights[:i])
        p, a, y = A['p'][tr], A['a'][tr], A['y'][tr]
        w = fit_w(p, a, y); wfolds.append((nt, w))
        pt, at = A['p'][te], A['a'][te]
        pred['raw'][te] = pt; pred['ask'][te] = at
        pred['shrink'][te] = w*pt+(1-w)*at
        pred['raw_cap'][te] = cap(pt, at)
        m = fit_stack(p, a, y); pred['stack'][te] = m.predict_proba(np.c_[lg(pt), lg(at)])[:,1]
    return A, pred, wfolds

def boot_delta(A, pa, pb, mask, reps=2000):
    ns = sorted(set(A['night'][mask])); per = {}
    for n in ns:
        m = mask & (A['night']==n); per[n] = (m.sum(), ((pa[m]-A['y'][m])**2).sum(), ((pb[m]-A['y'][m])**2).sum())
    arr = np.array([per[n] for n in ns]); d = []
    for _ in range(reps):
        idx = rng.integers(0, len(ns), len(ns)); s = arr[idx].sum(0); d.append((s[1]-s[2])/s[0])
    s = arr.sum(0)
    return float((s[1]-s[2])/s[0]), [float(np.percentile(d,2.5)), float(np.percentile(d,97.5))]

def reliability(p, a, y, bins=(0,.5,.6,.7,.75,.8,.85,.9,.95,1.001)):
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p>=lo)&(p<hi)
        if m.sum(): out.append(dict(bin=f'[{lo:.2f},{min(hi,1):.2f})', n=int(m.sum()), hit=round(float(y[m].mean()),4), model=round(float(p[m].mean()),4), ask=round(float(a[m].mean()),4)))
    return out

def run(rows, tag, out):
    res = {}
    for sport in ('nba','nhl','nfl'):
      for fam in ('all','prop','game'):
        sub = [r for r in rows if r['sport']==sport and (fam=='all' or r['fam']==fam)]
        if len({r['night'] for r in sub}) < 7 or len(sub) < 100: continue
        A, pred, wf = evaluate(sub, f'{sport}-{fam}')
        mask = ~np.isnan(pred['raw']); y = A['y']
        W = SL_W[sport]
        slf = W*A['p']+(1-W)*A['a']
        pred['sl_fixed'] = slf; pred['sl_fixed_cap'] = W*cap(A['p'],A['a'])+(1-W)*A['a']
        pred['prod'] = np.array([prod_p(dict(p=A['p'][i], a=A['a'][i], sport=sport, market=sub[i]['market'])) for i in range(len(sub))])
        pm = mask & (A['night'] >= '2026-11-10')   # prod blend fit on slates < 11-09
        sc = {k: dict(brier=round(brier(v[mask],y[mask]),5), ll=round(ll(v[mask],y[mask]),5)) for k,v in pred.items() if k!='prod' and k!='sl_vs_prod'}
        sc['prod'] = dict(brier=round(brier(pred['prod'][pm],y[pm]),5), ll=round(ll(pred['prod'][pm],y[pm]),5), n=int(pm.sum()))
        sc['_cmp_on_prod_mask'] = {k: dict(brier=round(brier(pred[k][pm],y[pm]),5), ll=round(ll(pred[k][pm],y[pm]),5)) for k in ('raw','ask','sl_fixed','shrink','stack')}
        d = {}
        for name, (x, z) in dict(raw_vs_ask=('raw','ask'), slfixed_vs_ask=('sl_fixed','ask'), slfixed_vs_raw=('sl_fixed','raw'),
                                  stack_vs_ask=('stack','ask'), shrink_vs_ask=('shrink','ask'), rawcap_vs_raw=('raw_cap','raw')).items():
            d[name] = boot_delta(A, pred[x], pred[z], mask)
        d['prod_vs_ask(n>=11-10)'] = boot_delta(A, pred['prod'], pred['ask'], pm)
        d['slfixed_vs_prod(n>=11-10)'] = boot_delta(A, pred['sl_fixed'], pred['prod'], pm)
        d['shrink_vs_prod(n>=11-10)'] = boot_delta(A, pred['shrink'], pred['prod'], pm)
        # chrono 70/30
        nights = sorted(set(A['night'])); cut = nights[int(len(nights)*0.7)]
        tr = A['night'] < cut; te = ~tr
        w70 = fit_w(A['p'][tr], A['a'][tr], y[tr]); ms = fit_stack(A['p'][tr], A['a'][tr], y[tr])
        ps = ms.predict_proba(np.c_[lg(A['p'][te]), lg(A['a'][te])])[:,1]
        chrono = dict(cut=cut, w70=w70, n_test=int(te.sum()), brier_raw=round(brier(A['p'][te],y[te]),5), brier_ask=round(brier(A['a'][te],y[te]),5),
                      brier_shrink=round(brier((w70*A['p']+(1-w70)*A['a'])[te],y[te]),5), brier_slfixed=round(brier(slf[te],y[te]),5), brier_stack=round(brier(ps,y[te]),5),
                      ll_raw=round(ll(A['p'][te],y[te]),5), ll_ask=round(ll(A['a'][te],y[te]),5), ll_slfixed=round(ll(slf[te],y[te]),5), ll_stack=round(ll(ps,y[te]),5),
                      stack_coef=[round(float(c),4) for c in ms.coef_[0]], stack_icpt=round(float(ms.intercept_[0]),4))
        ws = [w for _, w in wf]
        # LONO weight
        lono = []
        for nt in nights:
            t = A['night']!=nt; lono.append(fit_w(A['p'][t], A['a'][t], y[t]))
        # calibration slope on test fold of raw / ask / slfixed (forward)
        cal = {k: dict(zip(('slope','icpt'), [round(v,3) for v in slope_int(np.clip(pred[k][mask],EPS,1-EPS), y[mask])])) for k in ('raw','ask','sl_fixed')}
        hi = A['p'] >= .95
        high = dict(n=int(hi.sum()), hit=round(float(y[hi].mean()),4) if hi.sum() else None, model=round(float(A['p'][hi].mean()),4) if hi.sum() else None, ask=round(float(A['a'][hi].mean()),4) if hi.sum() else None, nights=len(set(A['night'][hi])))
        res[f'{sport}|{fam}'] = dict(n=len(sub), nights=len(nights), n_eval=int(mask.sum()), scores=sc, deltas=d, chrono=chrono,
                                    expanding_w=dict(min=min(ws), max=max(ws), median=float(np.median(ws)), last=ws[-1], all=[round(w,2) for w in ws]),
                                    lono_w=dict(min=min(lono), max=max(lono), median=float(np.median(lono))), calib=cal, ge95=high,
                                    reliability=reliability(A['p'],A['a'],y))
        r = res[f'{sport}|{fam}']
        print(f"\n== {tag} {sport}|{fam} n={len(sub)} nights={len(nights)} eval n={r['n_eval']}")
        for k,v in sc.items(): print('  ', k, v)
        for k,v in d.items(): print('   delta', k, round(v[0],5), [round(x,5) for x in v[1]])
        print('   chrono', chrono); print('   expanding w', r['expanding_w']); print('   lono w', r['lono_w']); print('   calib', cal); print('   >=.95', high)
    json.dump(res, open(out,'w'), indent=1)
    return res

if __name__ == '__main__':
    d = os.path.dirname(os.path.abspath(__file__))
    run(load(False), 'pick-side', d+'/results_pickside.json')
    run(load(True), 'both-sides', d+'/results_bothsides.json')
