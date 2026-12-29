"""R4 scorer (frozen per PREREG.md, commit 9d0fa4208). --dry: synthetic outcomes for code testing only."""
import json, os, sys, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H)); from common import *
DRY = '--dry' in sys.argv; OUTD = os.path.join(H, 'dry' if DRY else 'out'); os.makedirs(OUTD, exist_ok=True)
FAM = {'KXNBAPTS': 'nba_pts', 'KXNBA3PT': 'nba_3pm', 'KXNBAREB': 'nba_reb', 'KXNBAAST': 'nba_ast', 'KXNHLPTS': 'nhl_pts'}
U = {u['ticker']: u for u in json.load(open(os.path.join(H, 'cache', 'universe.json')))}
rows = []; nfetched = 0; scalar = 0
for l in open(os.path.join(H, 'cache', 'candles.jsonl')):
    d = json.loads(l); u = U.get(d['ticker']); nfetched += 1
    if u is None: continue
    if u['result'] not in ('yes', 'no'): scalar += 1; continue
    cs = [c for c in d['c'] if c['ts'] <= u['start_ts'] and c['bid'] is not None and c['ask'] is not None]
    if not cs: continue
    c = max(cs, key=lambda c: c['ts']); bid, ask = float(c['bid']), float(c['ask'])
    if not (0 < bid <= ask < 1): continue
    y = 1 if u['result'] == 'yes' else 0
    for side, a, yy in (('YES', ask, y), ('NO', 1 - bid, 1 - y)):
        if 0.02 <= a <= 0.98: rows.append(dict(fam=FAM[u['series']], side=side, ticker=u['ticker'], g=u['event'].split('-')[1], date=u['date'], a=a, y=yy))
D = pd.DataFrame(rows).drop_duplicates(['ticker', 'side'])
if DRY: D['y'] = (np.random.default_rng(1).random(len(D)) < D.a).astype(int)
D['test'] = D.date >= '2026-03-01'; D['ha'] = (D.y - D.a) * 100; D['r'] = (D.y - D.a - fee(D.a)) * 100
meta = dict(fetched=nfetched, universe=len(U), frac_fetched=nfetched / len(U), scalar=scalar, sides=len(D), train=int((~D.test).sum()), test=int(D.test.sum()),
            train_games=int(D[~D.test].g.nunique()), test_games=int(D[D.test].g.nunique()), train_dates=int(D[~D.test].date.nunique()), test_dates=int(D[D.test].date.nunique()))
BANDS = [(.50, .70), (.70, .825), (.825, .90), (.90, .981)]; rec = []; grid = []; cal = []
for (fam, side), d in D.groupby(['fam', 'side']):
    tr, te = d[~d.test], d[d.test]
    for lo, hi in BANDS:
        x, xt = te[(te.a >= lo) & (te.a < hi)], tr[(tr.a >= lo) & (tr.a < hi)]
        r = cboot(x.ha, x.g); rr = cboot(x.r, x.g); t = cboot(xt.ha, xt.g, b=500); hr = (x.y.mean() / x.a.mean()) if len(x) else None
        grid.append(dict(cell=f'{fam}|{side}|{lo:.3f}-{min(hi, .98):.3f}', fam=fam, side=side, band=f'{lo:.3f}-{min(hi, .98):.3f}', stat='test_hit_minus_ask', est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games'],
                         hit=x.y.mean() if len(x) else None, ask=x.a.mean() if len(x) else None, hit_over_ask=hr, r_c=rr['est'], r_lo=rr['lo'], r_hi=rr['hi'], train_est=t['est'], train_lo=t['lo'], train_hi=t['hi'], train_n=t['n']))
    if len(tr) > 50 and len(te) > 50:
        b = logfit(logit(tr.a), tr.y); p = logpred(b, logit(te.a))
        for nm, fn in (('C_lin_dBrier', brier), ('C_lin_dLogloss', ll)):
            r = cboot(fn(p, te.y.values) - fn(te.a.values, te.y.values), te.g); rec.append(dict(cell=f'{fam}|{side}', stat=nm, est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games'], a0=b[0], b=b[1]))
        for a_ in (.80, .825, .85, .90, .95): cal.append(dict(cell=f'{fam}|{side}', ask=a_, C_lin_p=float(logpred(b, logit(np.array([a_])))[0])))
te = D[D.test]; x = te[te.a >= .825]; r = cboot(x.ha, x.g); rec.append(dict(cell='ALL', stat='test_hit_minus_ask_ask>=.825', est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games']))
# Amendment A1 (b): same-player pairs, NBA, TEST (and train descriptive)
def pairs(df):
    z = df[df.fam.str.startswith('nba') & df.a.between(.70, .98)].copy(); z['player'] = z.ticker.str.split('-').str[2]
    z['dist'] = (z.a - .85).abs(); z = z.sort_values('dist').drop_duplicates(['player', 'g', 'fam', 'side'])
    out = []
    for (pl, g), q in z.groupby(['player', 'g']):
        q = q.drop_duplicates('fam') if False else q
        rr = q.to_dict('records')
        for i in range(len(rr)):
            for j in range(i + 1, len(rr)):
                a, b = rr[i], rr[j]
                if a['fam'] == b['fam']: continue
                t = 'YY' if a['side'] == b['side'] == 'YES' else 'NN' if a['side'] == b['side'] == 'NO' else 'YN'
                out.append(dict(type=t, g=g, j=a['y'] * b['y'], pa=a['a'] * b['a']))
    return pd.DataFrame(out)
def ratio_ci(df):
    u, inv = np.unique(df.g.values, return_inverse=True); k = len(u); sj = np.bincount(inv, df.j.values, k); sp = np.bincount(inv, df.pa.values, k)
    rng = np.random.default_rng(SEED); bs = []
    for _ in range(B):
        w = np.bincount(rng.integers(0, k, k), minlength=k); bs.append((w @ sj) / (w @ sp))
    est = sj.sum() / sp.sum(); lo, hi = np.percentile(bs, [2.5, 97.5]); se = np.std(bs, ddof=1)
    return est, float(lo), float(hi), float(2 * (1 - 0.5 * (1 + math.erf(abs(est - 1) / se / math.sqrt(2))))) if se > 0 else 1.0, k
import math
PT, PR = pairs(D[D.test]), pairs(D[~D.test])
for t in ('NN', 'YY', 'YN'):
    x = PT[PT.type == t] if len(PT) else PT
    if len(x):
        est, lo, hi, p, k = ratio_ci(x); xt = PR[PR.type == t] if len(PR) else PR
        rec.append(dict(cell=f'PAIR_{t}', stat='joint_hit_over_ask_product', est=est, lo=lo, hi=hi, p=p, n=len(x), n_games=k, hit=x.j.mean(), ask=x.pa.mean(), train_est=(xt.j.sum() / xt.pa.sum()) if len(xt) else None, train_n=len(xt)))
# Amendment A1 (c): NBA points 10+ rung YES
for thr in (.90, .95):
    te_ = D[D.test]; x = te_[(te_.fam == 'nba_pts') & (te_.side == 'YES') & (te_.a >= thr) & te_.ticker.str.endswith('-10')]
    r = cboot(x.ha, x.g); rec.append(dict(cell=f'NBA_PTS_10plus_YES_ask>={thr}', stat='test_hit_minus_ask', est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games'], hit=x.y.mean() if len(x) else None, ask=x.a.mean() if len(x) else None))
G = pd.DataFrame(grid); ok = G.train_est.notna() & G.est.notna()
# persistence slope: weighted LS of test cell bias on train cell bias, game bootstrap over test games (train biases held fixed)
def cellkey(df):
    k = df.fam + '|' + df.side + '|'
    b = pd.cut(df.a, [0.5, .70, .825, .90, .981], right=False, labels=['0.500-0.700', '0.700-0.825', '0.825-0.900', '0.900-0.980']); return k + b.astype(str)
te = te.assign(cell=cellkey(te)); tb = dict(zip(G.cell, G.train_est))
te = te[te.cell.isin(G.cell[ok])]
def slope(df):
    s = df.groupby('cell').agg(m=('ha', 'mean'), n=('ha', 'size')); xx = np.array([tb[c] for c in s.index]); w = s.n.values; yv = s.m.values
    xm = np.average(xx, weights=w); ym = np.average(yv, weights=w); return float(np.sum(w * (xx - xm) * (yv - ym)) / np.sum(w * (xx - xm) ** 2))
est = slope(te); u = te.g.unique(); rng = np.random.default_rng(SEED); bs = []
gi = {g: i for i, g in enumerate(u)}; grp = [te.index[te.g == g] for g in u]
for _ in range(B):
    pick = rng.integers(0, len(u), len(u)); bs.append(slope(te.loc[np.concatenate([grp[i] for i in pick])]))
lo, hi = np.percentile(bs, [2.5, 97.5]); se = np.std(bs, ddof=1); import math
rec.append(dict(cell='GRID', stat='persistence_slope', est=est, lo=float(lo), hi=float(hi), p=float(2 * (1 - 0.5 * (1 + math.erf(abs(est) / se / math.sqrt(2))))) if se > 0 else 1.0, n=len(te), n_games=len(u)))
R = pd.concat([G, pd.DataFrame(rec)], ignore_index=True); R['holm_p'] = holm(R.p.fillna(1).values); meta['holm_family'] = len(R)
R.to_csv(os.path.join(OUTD, 'results.csv'), index=False); pd.DataFrame(cal).to_csv(os.path.join(OUTD, 'calibrated_p.csv'), index=False); json.dump(meta, open(os.path.join(OUTD, 'meta.json'), 'w'), indent=1)
pd.set_option('display.width', 250); print(meta); print(R[['cell', 'stat', 'n', 'n_games', 'hit', 'ask', 'est', 'lo', 'hi', 'r_c', 'train_est', 'holm_p']].round(3).to_string())
