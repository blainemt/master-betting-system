#!/usr/bin/env python3
"""Strategy Lab Exp 4 (cycle 1, Nov 28 2026): does any MARKET-ONLY formula beat the Kalshi ask out-of-sample?
(favorite-longshot bias / ask recalibration; backlog B-MKT-07 + B-MKT-09; v1 next-step #3 "ask minus a small constant").

PAPER ONLY. Read-only on data/paper_trial_2026-11-06_to_2026-12-05/days/*/leg_grades_*.json.gz (frozen pregame ask, settled result).

Spec (fixed before looking at the test split):
- Rows: every graded side (yes AND no) with 0.02 <= ask <= 0.98. A row = "buy this side at its frozen ask".
- Split: chronological by night, first nights holding ~70% of rows = TRAIN, rest = TEST.
- Bands: [.02,.10) [.10,.20) ... [.80,.90) [.90,.95) [.95,.98].
- Per-$1 ROI of buying at ask with Kalshi taker fee f = 0.07*a*(1-a) per contract: pnl = y/(a+f)*1 - 1 per $ staked.
- Rule A ("FLB bands"): bands with TRAIN ROI > 0 -> pooled TEST ROI (flat $1 per side).
- Rule B ("isotonic ask"): isotonic map ask->p fitted on TRAIN; on TEST compare Brier/log-loss vs raw ask; and bet sides where
  iso_p > a+f (flat $1) -> TEST ROI.
- Rule C ("logit-linear ask"): logistic regression of y on logit(ask) fitted on TRAIN; same scoring as B.
- CIs: 95% bootstrap resampling TEST nights (cluster), 4000 reps, seed 20261128.
- Secondary: same by sport (nba/nhl/nfl), and k=3 / k=5 one-per-game parlays of Rule-A sides (product of asks, fee on combo).
"""
import json, gzip, glob, os, math, random, collections
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/exp4_results.json')
random.seed(20261128); np.random.seed(20261128)
EPS = 1e-4
BANDS = [(.02, .10)] + [(round(x / 10, 2), round(x / 10 + .1, 2)) for x in range(1, 9)] + [(.90, .95), (.95, .981)]

def fee(a): return 0.07 * a * (1 - a)

def load():
    rows = []
    for dd in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*'))):
        fs = sorted(glob.glob(dd + '/leg_grades_*.json.gz'))
        if not fs: continue
        night = os.path.basename(dd); seen = set()
        for l in json.load(gzip.open(fs[-1])):
            if l.get('grade') not in ('win', 'loss'): continue
            a = l.get('ask')
            if a is None or not (0.02 <= a <= 0.98): continue
            k = (l['ticker'], l.get('side'))
            if k in seen: continue
            seen.add(k)
            game = l['ticker'].split('-')[1] if '-' in l['ticker'] else l['ticker']
            rows.append(dict(night=night, ticker=l['ticker'], side=l.get('side'), sport=l.get('league'), game=game,
                             a=float(a), y=int(l['grade'] == 'win'), mp=l.get('model_p')))
    return rows

def split(rows, frac=0.70):
    c = collections.Counter(r['night'] for r in rows); tot = sum(c.values()); acc = 0; tr = []
    for d in sorted(c):
        if acc / tot >= frac: break
        tr.append(d); acc += c[d]
    return tr, [d for d in sorted(c) if d not in tr]

def pnl(r): return r['y'] / (r['a'] + fee(r['a'])) - 1.0

def roi(rs):
    return sum(pnl(r) for r in rs) / len(rs) if rs else None

def boot(rs, stat, reps=4000):
    g = collections.defaultdict(list)
    for r in rs: g[r['night']].append(r)
    units = list(g.values()); vals = []
    if not units: return None
    for _ in range(reps):
        s = [x for _ in units for x in random.choice(units)]
        v = stat(s)
        if v is not None: vals.append(v)
    vals.sort()
    return [round(vals[int(.025 * len(vals))], 5), round(vals[int(.975 * len(vals)) - 1], 5)]

def band_of(a):
    for lo, hi in BANDS:
        if lo <= a < hi: return f'{lo:.2f}-{min(hi, .98):.2f}'
    return None

def brier(p, y): return float(np.mean((p - y) ** 2))
def ll(p, y):
    p = np.clip(p, EPS, 1 - EPS); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def lg(p): p = np.clip(p, EPS, 1 - EPS); return np.log(p / (1 - p))

def band_table(rs):
    out = {}
    for b in [band_of(x) for x in [lo for lo, _ in BANDS]]:
        s = [r for r in rs if band_of(r['a']) == b]
        if not s: continue
        out[b] = dict(n=len(s), nights=len({r['night'] for r in s}), hit=round(sum(r['y'] for r in s) / len(s), 4),
                      mean_ask=round(sum(r['a'] for r in s) / len(s), 4),
                      hit_minus_ask=round(sum(r['y'] - r['a'] for r in s) / len(s), 4), roi=round(roi(s), 4))
    return out

def parlays(rs, k, per_night=10):
    """one-per-game k-leg parlays of the given sides, highest ask first; price prod(ask), fee on combo price."""
    out = []
    by = collections.defaultdict(list)
    for r in rs: by[r['night']].append(r)
    for n, L in by.items():
        L = sorted(L, key=lambda r: (-r['a'], r['ticker'])); used = set(); made = 0
        while made < per_night:
            cur, games = [], set()
            for i, r in enumerate(L):
                if i in used or r['game'] in games: continue
                cur.append(i); games.add(r['game'])
                if len(cur) == k: break
            if len(cur) < k: break
            used.update(cur); legs = [L[i] for i in cur]
            c = math.prod(r['a'] for r in legs); y = int(all(r['y'] for r in legs))
            out.append(dict(night=n, a=c, y=y)); made += 1
    return out

def main():
    rows = load()
    tr_n, te_n = split(rows)
    TR = [r for r in rows if r['night'] in tr_n]; TE = [r for r in rows if r['night'] in te_n]
    res = dict(n_rows=len(rows), nights=sorted({r['night'] for r in rows}), train_nights=tr_n, test_nights=te_n,
               n_train=len(TR), n_test=len(TE), by_sport=dict(collections.Counter(r['sport'] for r in rows)))
    res['bands_train'] = band_table(TR); res['bands_test'] = band_table(TE)
    # all-sides baseline
    res['all_sides_roi'] = dict(train=round(roi(TR), 4), test=round(roi(TE), 4), test_ci=boot(TE, roi))
    # Rule A
    sel = [b for b, v in res['bands_train'].items() if v['roi'] > 0]
    A = [r for r in TE if band_of(r['a']) in sel]
    res['ruleA'] = dict(bands=sel, train_n=sum(res['bands_train'][b]['n'] for b in sel),
                        train_roi=round(roi([r for r in TR if band_of(r['a']) in sel]), 4) if sel else None,
                        test_n=len(A), test_roi=round(roi(A), 4) if A else None, test_ci=boot(A, roi) if A else None,
                        test_hit_minus_ask=round(sum(r['y'] - r['a'] for r in A) / len(A), 4) if A else None)
    # Rule B / C: recalibrated ask
    atr = np.array([r['a'] for r in TR]); ytr = np.array([r['y'] for r in TR], float)
    ate = np.array([r['a'] for r in TE]); yte = np.array([r['y'] for r in TE], float)
    iso = IsotonicRegression(y_min=.001, y_max=.999, out_of_bounds='clip').fit(atr, ytr)
    lr = LogisticRegression(C=1e6, max_iter=2000).fit(lg(atr)[:, None], ytr)
    preds = dict(ask=ate, isotonic=iso.predict(ate), logit_ask=lr.predict_proba(lg(ate)[:, None])[:, 1])
    idx_by_night = collections.defaultdict(list)
    for i, r in enumerate(TE): idx_by_night[r['night']].append(i)
    nights = list(idx_by_night)
    sc = {}
    for m, p in preds.items():
        sc[m] = dict(brier=round(brier(p, yte), 5), logloss=round(ll(p, yte), 5))
        if m != 'ask':
            d = (p - yte) ** 2 - (ate - yte) ** 2
            dl = (-(yte * np.log(np.clip(p, EPS, 1 - EPS)) + (1 - yte) * np.log(np.clip(1 - p, EPS, 1 - EPS)))) - \
                 (-(yte * np.log(ate) + (1 - yte) * np.log(1 - ate)))
            bs, bl = [], []
            for _ in range(4000):
                ii = [j for _ in nights for j in idx_by_night[random.choice(nights)]]
                bs.append(d[ii].mean()); bl.append(dl[ii].mean())
            bs.sort(); bl.sort()
            sc[m].update(d_brier_vs_ask=round(float(d.mean()), 5), d_brier_ci=[round(bs[100], 5), round(bs[3899], 5)],
                         d_logloss_vs_ask=round(float(dl.mean()), 5), d_logloss_ci=[round(bl[100], 5), round(bl[3899], 5)])
            bet = [r for r, pp in zip(TE, p) if pp > r['a'] + fee(r['a'])]
            sc[m].update(bets_n=len(bet), bets_roi=round(roi(bet), 4) if bet else None, bets_ci=boot(bet, roi) if bet else None)
    res['recal_test'] = sc
    res['logit_ask_coef'] = dict(intercept=round(float(lr.intercept_[0]), 4), slope=round(float(lr.coef_[0][0]), 4))
    res['isotonic_map_train'] = {f'{x:.2f}': round(float(iso.predict([x])[0]), 4) for x in (.05, .1, .2, .3, .4, .5, .6, .7, .8, .85, .9, .95)}
    # by sport (Rule A bands chosen per sport on train)
    bs = {}
    for sp in ('nba', 'nhl', 'nfl'):
        tr = [r for r in TR if r['sport'] == sp]; te = [r for r in TE if r['sport'] == sp]
        if not tr or not te: bs[sp] = dict(train_n=len(tr), test_n=len(te)); continue
        bt = band_table(tr); s2 = [b for b, v in bt.items() if v['roi'] > 0 and v['n'] >= 100]
        a2 = [r for r in te if band_of(r['a']) in s2]
        bs[sp] = dict(train_n=len(tr), test_n=len(te), test_nights=len({r['night'] for r in te}), bands=s2,
                      train_roi=round(roi([r for r in tr if band_of(r['a']) in s2]), 4) if s2 else None,
                      test_bets=len(a2), test_roi=round(roi(a2), 4) if a2 else None, test_ci=boot(a2, roi) if a2 else None,
                      all_sides_test_roi=round(roi(te), 4))
    res['ruleA_by_sport'] = bs
    # parlays of Rule-A sides and of plain favorites (ask .70-.90)
    pr = {}
    fav_tr = [r for r in TR if .70 <= r['a'] < .90]; fav_te = [r for r in TE if .70 <= r['a'] < .90]
    for name, trs, tes in (('ruleA_sides', [r for r in TR if band_of(r['a']) in sel], A), ('fav_.70-.90', fav_tr, fav_te)):
        for k in (3, 5):
            ptr, pte = parlays(trs, k), parlays(tes, k)
            pr[f'{name}_k{k}'] = dict(train_n=len(ptr), train_wins=sum(p['y'] for p in ptr), train_roi=round(roi(ptr), 4) if ptr else None,
                                      test_n=len(pte), test_wins=sum(p['y'] for p in pte), test_roi=round(roi(pte), 4) if pte else None,
                                      test_ci=boot(pte, roi) if pte else None,
                                      test_mean_price=round(sum(p['a'] for p in pte) / len(pte), 4) if pte else None)
    res['parlays'] = pr
    json.dump(res, open(OUT, 'w'), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ('bands_train', 'bands_test', 'nights')}, indent=1))
    print('TRAIN bands'); [print(' ', b, v) for b, v in res['bands_train'].items()]
    print('TEST bands'); [print(' ', b, v) for b, v in res['bands_test'].items()]

if __name__ == '__main__':
    main()
