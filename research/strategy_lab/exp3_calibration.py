#!/usr/bin/env python3
"""Strategy Lab Exp 3: per-sport calibration of model probability (PAPER research, read-only).
Data: data/paper_trial_2026-11-06_to_2026-12-05/days/<night>/leg_grades_*.json.gz (pregame-frozen model_p,
Kalshi ask at freeze, settled grade), one row per ticker = the side with the higher model_p.
Also checks claims on real ticket legs (research/strategy_lab/real_legs_graded.json, if present).
Methods: raw model, market ask, linear shrink a*model+(1-a)*ask, Platt on logit(model), beta calibration,
isotonic on model, stacked logistic on [logit(model), logit(ask)].
Validation: leave-one-night-out CV and a chronological 70/30 split; night-cluster bootstrap for deltas.
Output: research/strategy_lab/exp3_results.json
"""
import json, gzip, glob, os, math, collections, random
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/exp3_results.json')
EPS = 1e-3
rng = np.random.default_rng(20261128)

def lg(p): p = np.clip(p, EPS, 1 - EPS); return np.log(p / (1 - p))
def brier(p, y): return float(np.mean((p - y) ** 2))
def ll(p, y): p = np.clip(p, EPS, 1 - EPS); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def wilson(w, n, z=1.96):
    if n == 0: return None
    ph = w / n; d = 1 + z * z / n; c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]

def load_paper():
    rows = []
    for dd in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*'))):
        fs = sorted(glob.glob(dd + '/leg_grades_*.json.gz'))
        if not fs: continue
        night = os.path.basename(dd)
        best = {}
        for l in json.load(gzip.open(fs[-1])):
            if l.get('grade') not in ('win', 'loss'): continue
            p, a = l.get('model_p'), l.get('ask')
            if p is None or a is None or not (0 < a < 1) or not (0 <= p <= 1): continue
            t = l['ticker']
            if t not in best or p > best[t]['p']:
                best[t] = dict(night=night, ticker=t, sport=l.get('league'), market=l.get('market'), mtype=l.get('market_type'),
                               direction=l.get('direction'), side=l.get('side'), p=float(p), ask=float(a), y=int(l['grade'] == 'win'))
        rows += list(best.values())
    return rows

# ---- calibrators: fit(train arrays) -> predict(test arrays)
def m_raw(tr, te): return te['p']
def m_ask(tr, te): return te['a']
def m_shrink(tr, te):
    best = min(np.linspace(0, 1, 101), key=lambda w: ll(w * tr['p'] + (1 - w) * tr['a'], tr['y']))
    m_shrink.last = float(best); return best * te['p'] + (1 - best) * te['a']
def _lr(Xtr, y, Xte):
    m = LogisticRegression(C=1e6, max_iter=2000).fit(Xtr, y); return m.predict_proba(Xte)[:, 1], m
def m_platt(tr, te): return _lr(lg(tr['p'])[:, None], tr['y'], lg(te['p'])[:, None])[0]
def m_beta(tr, te):
    f = lambda p: np.c_[np.log(np.clip(p, EPS, 1 - EPS)), -np.log(np.clip(1 - p, EPS, 1 - EPS))]
    return _lr(f(tr['p']), tr['y'], f(te['p']))[0]
def m_iso(tr, te):
    r = IsotonicRegression(y_min=0.001, y_max=0.999, out_of_bounds='clip').fit(tr['p'], tr['y']); return r.predict(te['p'])
def m_stack(tr, te): return _lr(np.c_[lg(tr['p']), lg(tr['a'])], tr['y'], np.c_[lg(te['p']), lg(te['a'])])[0]
METHODS = dict(raw=m_raw, ask=m_ask, shrink=m_shrink, platt=m_platt, beta=m_beta, isotonic=m_iso, stack=m_stack)

def arr(rows): return dict(p=np.array([r['p'] for r in rows]), a=np.array([r['ask'] for r in rows]), y=np.array([r['y'] for r in rows], float),
                           n=np.array([r['night'] for r in rows]))

def lono(rows):
    """leave-one-night-out predictions for each method"""
    A = arr(rows); nights = sorted(set(A['n'])); pred = {k: np.zeros(len(rows)) for k in METHODS}
    for nt in nights:
        te = A['n'] == nt; tr = ~te
        TR = {k: v[tr] for k, v in A.items()}; TE = {k: v[te] for k, v in A.items()}
        for k, f in METHODS.items(): pred[k][te] = f(TR, TE)
    return A, pred

def score(A, pred, mask=None):
    m = np.ones(len(A['y']), bool) if mask is None else mask
    return {k: dict(brier=round(brier(v[m], A['y'][m]), 5), logloss=round(ll(v[m], A['y'][m]), 5)) for k, v in pred.items()} | dict(n=int(m.sum()), nights=len(set(A['n'][m])))

def boot_delta(A, pa, pb, mask=None, reps=2000):
    """night-cluster bootstrap of mean Brier(pa)-Brier(pb) and logloss diff; negative = pa better"""
    m = np.ones(len(A['y']), bool) if mask is None else mask
    nights = sorted(set(A['n'][m])); idx = {nt: np.where(m & (A['n'] == nt))[0] for nt in nights}
    db = (pa - A['y']) ** 2 - (pb - A['y']) ** 2
    cl = lambda p: np.clip(p, EPS, 1 - EPS)
    dl = -(A['y'] * np.log(cl(pa)) + (1 - A['y']) * np.log(1 - cl(pa))) + (A['y'] * np.log(cl(pb)) + (1 - A['y']) * np.log(1 - cl(pb)))
    bs, ls = [], []
    for _ in range(reps):
        s = np.concatenate([idx[nights[i]] for i in rng.integers(0, len(nights), len(nights))])
        bs.append(db[s].mean()); ls.append(dl[s].mean())
    q = lambda v: [round(float(np.percentile(v, 2.5)), 5), round(float(np.percentile(v, 97.5)), 5)]
    allm = np.where(m)[0]
    return dict(brier_diff=round(float(db[allm].mean()), 5), brier_ci=q(bs), ll_diff=round(float(dl[allm].mean()), 5), ll_ci=q(ls))

def bins(rows, edges=(0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0001)):
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        s = [r for r in rows if lo <= r['p'] < hi]
        if not s: continue
        w = sum(r['y'] for r in s)
        out.append(dict(bin=f'[{lo:.2f},{min(hi,1):.2f})', n=len(s), nights=len({r['night'] for r in s}), hit=round(w / len(s), 4), wilson95=wilson(w, len(s)),
                        mean_model=round(sum(r['p'] for r in s) / len(s), 4), mean_ask=round(sum(r['ask'] for r in s) / len(s), 4)))
    return out

def final_fit(rows):
    A = arr(rows); out = {}
    w = min(np.linspace(0, 1, 101), key=lambda w: ll(w * A['p'] + (1 - w) * A['a'], A['y'])); out['shrink_weight_on_model'] = round(float(w), 2)
    _, m = _lr(lg(A['p'])[:, None], A['y'], lg(A['p'])[:, None]); out['platt'] = dict(intercept=round(float(m.intercept_[0]), 4), slope_logit_model=round(float(m.coef_[0][0]), 4))
    _, m = _lr(np.c_[lg(A['p']), lg(A['a'])], A['y'], np.c_[lg(A['p']), lg(A['a'])])
    out['stack'] = dict(intercept=round(float(m.intercept_[0]), 4), coef_logit_model=round(float(m.coef_[0][0]), 4), coef_logit_ask=round(float(m.coef_[0][1]), 4))
    # stack coefficient night-bootstrap
    nights = sorted(set(A['n'])); idx = {nt: np.where(A['n'] == nt)[0] for nt in nights}; cs = []
    for _ in range(300):
        s = np.concatenate([idx[nights[i]] for i in rng.integers(0, len(nights), len(nights))])
        _, m2 = _lr(np.c_[lg(A['p'][s]), lg(A['a'][s])], A['y'][s], np.c_[lg(A['p'][:1]), lg(A['a'][:1])]); cs.append([m2.intercept_[0], *m2.coef_[0]])
    cs = np.array(cs)
    out['stack_ci95'] = {k: [round(float(np.percentile(cs[:, i], 2.5)), 4), round(float(np.percentile(cs[:, i], 97.5)), 4)] for i, k in enumerate(['intercept', 'coef_logit_model', 'coef_logit_ask'])}
    iso = IsotonicRegression(y_min=0.001, y_max=0.999, out_of_bounds='clip').fit(A['p'], A['y'])
    grid = [0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 0.98]
    out['isotonic_map'] = {str(g): round(float(iso.predict([g])[0]), 4) for g in grid}
    return out

def main():
    rows = load_paper()
    res = dict(data=dict(rows=len(rows), nights=sorted({r['night'] for r in rows}), by_sport=dict(collections.Counter(r['sport'] for r in rows))))
    # claim checks on paper pool
    claims = {}
    for sp, lo, hi in (('nba', 0.95, 1.01), ('nfl', 0.80, 0.90), ('nhl', 0.95, 1.01), ('nba', 0.80, 0.90), ('nhl', 0.80, 0.90), ('nfl', 0.95, 1.01)):
        s = [r for r in rows if r['sport'] == sp and lo <= r['p'] < hi]
        w = sum(r['y'] for r in s)
        claims[f'paper_{sp}_{lo}-{min(hi,1)}'] = dict(n=len(s), nights=len({r['night'] for r in s}), hit=round(w / len(s), 4) if s else None, wilson95=wilson(w, len(s)),
                                                       mean_model=round(sum(r['p'] for r in s) / len(s), 4) if s else None, mean_ask=round(sum(r['ask'] for r in s) / len(s), 4) if s else None)
    rp = os.path.join(ROOT, 'research/strategy_lab/real_legs_graded.json')
    if os.path.exists(rp):
        real = [r for r in json.load(open(rp)) if r.get('hit') is not None and r.get('p') is not None]
        for sp, lo, hi in (('nba', 0.95, 1.01), ('nfl', 0.80, 0.90), ('nba', 0.80, 0.90), ('nhl', 0.80, 0.90), ('nhl', 0.95, 1.01), ('nfl', 0.90, 1.01)):
            s = [r for r in real if r['sport'] == sp and lo <= r['p'] < hi]; w = sum(r['hit'] for r in s)
            claims[f'real_tickets_{sp}_{lo}-{min(hi,1)}'] = dict(n=len(s), nights=len({r['date'] for r in s}), hit=round(w / len(s), 4) if s else None, wilson95=wilson(w, len(s)),
                                                                  mean_model=round(sum(r['p'] for r in s) / len(s), 4) if s else None,
                                                                  mean_ask=round(sum(r['ask'] for r in s if r.get('ask')) / max(1, sum(1 for r in s if r.get('ask'))), 4) if s else None)
    res['claims'] = claims
    res['by_sport'] = {}
    for sp in ('nba', 'nhl', 'nfl'):
        R = [r for r in rows if r['sport'] == sp]
        if len(R) < 200: continue
        A, pred = lono(R)
        hi = A['p'] >= 0.75
        nights = sorted(set(A['n'])); cut = nights[int(round(0.7 * len(nights)))]
        trR = [r for r in R if r['night'] < cut]; teR = [r for r in R if r['night'] >= cut]
        TR, TE = arr(trR), arr(teR)
        chrono = {k: f(TR, TE) for k, f in METHODS.items()}
        chrono_shrink_w = m_shrink.last if (m_shrink(TR, TE) is not None) else None
        sd = dict(n=len(R), nights=len(nights), bins_model=bins(R),
                  lono_all=score(A, pred), lono_p_ge_75=score(A, pred, hi),
                  lono_delta_vs_ask={k: boot_delta(A, pred[k], pred['ask']) for k in ('raw', 'shrink', 'platt', 'beta', 'isotonic', 'stack')},
                  lono_delta_vs_raw={k: boot_delta(A, pred[k], pred['raw']) for k in ('ask', 'shrink', 'platt', 'beta', 'isotonic', 'stack')},
                  lono_delta_vs_ask_p_ge_75={k: boot_delta(A, pred[k], pred['ask'], hi) for k in ('raw', 'shrink', 'platt', 'isotonic', 'stack')},
                  chrono=dict(train_nights=f'{nights[0]}..{nights[nights.index(cut)-1]}', test_nights=f'{cut}..{nights[-1]}', n_train=len(trR), n_test=len(teR),
                              test=score(TE, chrono), test_p_ge_75=score(TE, chrono, TE['p'] >= 0.75), shrink_w_fit_on_train=chrono_shrink_w,
                              delta_vs_ask={k: boot_delta(TE, chrono[k], chrono['ask']) for k in ('raw', 'shrink', 'platt', 'isotonic', 'stack')}),
                  final_fit_all_nights=final_fit(R))
        res['by_sport'][sp] = sd
    json.dump(res, open(OUT, 'w'), indent=1)
    print(json.dumps(res['claims'], indent=0)[:3000])
    for sp, sd in res['by_sport'].items():
        print('==', sp, sd['n'], sd['nights']); print('lono', sd['lono_all']); print('lono>=.75', sd['lono_p_ge_75']); print('chrono', sd['chrono']['test'])
        print('final', sd['final_fit_all_nights'])

if __name__ == '__main__':
    main()
