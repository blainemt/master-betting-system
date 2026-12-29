#!/usr/bin/env python3
"""Exp 39 step B: forward grading on paper-trial nights 2026-11-28 + 2026-11-29 (11-29 graded by exp39_grade_1129.py).
(1) IDEA-35 NHL interim exactly per PREREG_IDEA35_NHL_FORWARD.md (same code path as idea35_forward_score.py, loader extended with 11-29).
(2) Re-score of the promoted ask-anchored leg_prob (data/engine/alt_ladder_v1.json, fitted 2026-11-28 on nights <= 11-27, so both nights are forward)
    vs raw model and vs raw ask, per league x family: Brier diff with game-clustered bootstrap CI (2000, seed 39).
(3) Min-probability check: legs with ask >= .80 / >= .90: hit - ask - taker fee, per league.
Universe for (2)/(3): every candidate leg row graded win/loss with ask and model_p (both sides of a ticker are kept; cluster = game).
PAPER / RESEARCH ONLY; reads only."""
import json, gzip, glob, os, sys, math, numpy as np, pandas as pd
SL = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(SL)); sys.path.insert(0, SL)
import exp11_idea32_under as e11
PT = os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days')
FILES = sorted(glob.glob(os.path.join(PT, '2026-*/leg_grades*.json.gz'))) + [os.path.join(SL, 'exp39_cache/leg_grades_2026-11-29.json.gz')]
# extend loader: e11.load globs PT/*/leg_grades*; make it also see the 11-29 cache file under dir name 2026-11-29
_g = glob.glob
def _glob(p, *a, **k):
    out = _g(p, *a, **k)
    if p.endswith('leg_grades*.json.gz'): out = sorted(out + [FILES[-1]])
    return out
e11.glob.glob = _glob
_bn = os.path.dirname
def _dn(p):
    if p == FILES[-1]: return os.path.join(PT, '2026-11-29')
    return _bn(p)
e11.os.path.dirname = _dn
K, _ = e11.load(); e11.os.path.dirname = _bn; e11.glob.glob = _g
EPS = 1e-4; clip = lambda p: np.clip(np.asarray(p, float), EPS, 1 - EPS); logit = lambda p: np.log(clip(p) / (1 - clip(p))); sig = lambda z: 1 / (1 + np.exp(-z))
def boot(v, cl, B=2000, seed=35):
    df = pd.DataFrame(dict(v=v, c=cl)).groupby('c')['v'].agg(['sum', 'count']); S, N = df['sum'].values, df['count'].values
    if len(S) < 3: return None
    r = np.random.default_rng(seed); o = np.sort([S[i].sum() / N[i].sum() for i in (r.integers(0, len(S), len(S)) for _ in range(B))])
    return [round(float(o[int(.025 * B)]), 5), round(float(o[int(.975 * B)]), 5)]
def llr(p, y): p = clip(p); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
res = dict(files=[os.path.relpath(f, ROOT) for f in FILES])
# ---- (1) IDEA-35 interim (verbatim logic of idea35_forward_score.py) ----
COEF = dict(primary=(1.2661, -0.1877), secondary=(1.1908, -0.1406))
F = K[K.date >= '2026-11-28'].copy(); N = F[(F.sport == 'nhl') & F.model.notna()].copy()
i35 = dict(nights=sorted(F.date.unique().tolist()), nhl_n=int(len(N)), nhl_games=int(N.gk.nunique()), nhl_by_night=N.groupby('date').size().to_dict())
hm = (N.hit - N.ask).values
for name, (a, c) in COEF.items():
    fp = sig(a * logit(N.p_dv.values) + c); e = fp - N.ask.values; o = {}
    for lab, m in [('ge1', e >= .01), ('ge2', e >= .02), ('ge3', e >= .03), ('lt1', e < .01), ('all', np.ones(len(e), bool))]:
        ci = boot(hm[m], N.gk.values[m]) if m.sum() > 5 and N.gk[m].nunique() >= 3 else None
        o[lab] = dict(n=int(m.sum()), games=int(N.gk[m].nunique()), nights=int(N.date[m].nunique()), hit_minus_ask_pts=round(float(hm[m].mean() * 100), 2) if m.any() else None,
                      ci_game_pts=[round(x * 100, 2) for x in ci] if ci else None,
                      by_night_pts={d: round(float(hm[m & (N.date.values == d)].mean() * 100), 2) for d in sorted(N.date.unique()) if (m & (N.date.values == d)).any()})
    y = N.hit.values.astype(float); d1 = llr(fp, y) - llr(N.p_dv.values, y); d2 = llr(fp, y) - llr(N.ask.values, y)
    o['ll_fit_minus_devig'] = [round(float(d1.mean()), 5), boot(d1, N.gk.values)]; o['ll_fit_minus_ask'] = [round(float(d2.mean()), 5), boot(d2, N.gk.values)]
    i35[name] = o
res['idea35_interim'] = i35
# ---- (2)/(3) all candidate legs ----
P = json.load(open(os.path.join(ROOT, 'data/engine/alt_ladder_v1.json')))['leg_prob']
rows = []
for f in FILES:
    d = '2026-11-29' if 'exp39_cache' in f else os.path.basename(os.path.dirname(f))
    if d < '2026-11-28': continue
    for l in json.load(gzip.open(f, 'rt')):
        if l.get('grade') not in ('win', 'loss') or not l.get('ask') or l.get('model_p') is None: continue
        fam = 'prop' if str(l['market']).startswith('PROP') else 'game'
        rows.append(dict(date=d, lg=l['league'], fam=fam, gk=d + l['ticker'].split('-')[1], ask=float(l['ask']), model=float(l['model_p']), y=int(l['grade'] == 'win'), mt=l.get('market_type')))
L = pd.DataFrame(rows)
def lp(r):
    k = f"{r.lg}|{r.fam}"
    if k not in P: return r.ask
    w, cap = P[k]['w'], P[k].get('model_cap', .95)
    return r.ask if (r.model >= cap or w <= 0) else w * r.model + (1 - w) * r.ask
L['lp'] = L.apply(lp, axis=1)
cal = {}
for (lg, fam), g in L.groupby(['lg', 'fam']):
    y = g.y.values; bm = (g.model - y) ** 2 - (g.ask - y) ** 2; bl = (g.lp - y) ** 2 - (g.ask - y) ** 2
    cal[f'{lg}|{fam}'] = dict(n=int(len(g)), games=int(g.gk.nunique()), nights=sorted(g.date.unique().tolist()), hit=round(float(y.mean()), 4), mean_ask=round(float(g.ask.mean()), 4), mean_model=round(float(g.model.mean()), 4),
        brier_model_minus_ask=[round(float(bm.mean()), 5), boot(bm.values, g.gk.values, seed=39)], brier_legprob_minus_ask=[round(float(bl.mean()), 5), boot(bl.values, g.gk.values, seed=39)],
        model_ge95_hit_minus_ask_pts=(lambda m: [int(m.sum()), round(float((g.y[m] - g.ask[m]).mean() * 100), 2) if m.any() else None])(g.model >= .95),
        by_night_brier_model_minus_ask={d: round(float(bm[g.date == d].mean()), 5) for d in sorted(g.date.unique())})
res['calibration_forward'] = cal
fee = lambda p: np.ceil(0.07 * p * (1 - p) * 100) / 100
mp = {}
for thr in (.80, .90):
    for lg, g in L[L.ask >= thr].groupby('lg'):
        v = (g.y - g.ask - fee(g.ask)).values
        mp[f'ask>={thr}|{lg}'] = dict(n=int(len(g)), games=int(g.gk.nunique()), hit=round(float(g.y.mean()), 4), mean_ask=round(float(g.ask.mean()), 4),
                                      net_pts=round(float(v.mean() * 100), 2), ci=[round(x * 100, 2) for x in (boot(v, g.gk.values, seed=39) or [np.nan, np.nan])])
res['min_prob_forward'] = mp
json.dump(res, open(os.path.join(SL, 'exp39_forward_results.json'), 'w'), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
