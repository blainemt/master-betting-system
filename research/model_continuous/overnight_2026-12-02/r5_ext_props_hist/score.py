"""R5 scorer (frozen per PREREG.md + A1). --dry: synthetic outcomes for code testing only (writes dry/)."""
import json, os, sys, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H)); from common import *
DRY = '--dry' in sys.argv; OUTD = os.path.join(H, 'dry' if DRY else 'out'); os.makedirs(OUTD, exist_ok=True)
U = {u['ticker']: u for u in json.load(open(os.path.join(H, 'cache', 'universe.json')))}
rows = []; nf = {}; scalar = {}
for l in open(os.path.join(H, 'cache', 'candles.jsonl')):
    d = json.loads(l); u = U.get(d['ticker'])
    if u is None: continue
    L = u['league']; nf[L] = nf.get(L, 0) + 1
    if u['result'] not in ('yes', 'no'): scalar[L] = scalar.get(L, 0) + 1; continue
    cs = [c for c in d['c'] if c['ts'] <= u['start_ts'] and c['bid'] is not None and c['ask'] is not None]
    if not cs: continue
    c = max(cs, key=lambda c: c['ts']); bid, ask = float(c['bid']), float(c['ask'])
    if bid > 1 or ask > 1: bid, ask = bid / 100, ask / 100
    if not (0 < bid <= ask < 1): continue
    y = 1 if u['result'] == 'yes' else 0
    for side, a, yy in (('YES', ask, y), ('NO', 1 - bid, 1 - y)):
        if 0.02 <= a <= 0.98: rows.append(dict(L=L, ser=u['series'], side=side, ticker=u['ticker'], g=u['event'].split('-')[1], date=u['date'], test=u['test'], a=a, y=yy))
D = pd.DataFrame(rows).drop_duplicates(['ticker', 'side'])
if DRY: D['y'] = (np.random.default_rng(1).random(len(D)) < D.a).astype(int)
D['ha'] = (D.y - D.a) * 100; D['r'] = (D.y - D.a - fee(D.a)) * 100
tot = pd.Series([u['league'] for u in U.values()]).value_counts().to_dict()
meta = {L: dict(budget=int(tot.get(L, 0)), fetched=nf.get(L, 0), frac=nf.get(L, 0) / max(tot.get(L, 1), 1), scalar=scalar.get(L, 0), sides=int((D.L == L).sum()),
                test_sides=int(((D.L == L) & D.test).sum()), test_games=int(D[(D.L == L) & D.test].g.nunique()), train_games=int(D[(D.L == L) & ~D.test].g.nunique())) for L in tot}
res = []
def add(cell, stat, x, xt, extra=None):
    r = cboot(x.ha, x.g); rr = cboot(x.r, x.g); t = cboot(xt.ha, xt.g, b=500)
    d = dict(cell=cell, stat=stat, est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games'], hit=x.y.mean() if len(x) else None, ask=x.a.mean() if len(x) else None,
             hit_over_ask=(x.y.mean() / x.a.mean()) if len(x) else None, r_c=rr['est'], r_lo=rr['lo'], r_hi=rr['hi'], train_est=t['est'], train_lo=t['lo'], train_hi=t['hi'], train_n=t['n'],
             thin=bool(r['n'] < 30 or r['n_games'] < 5))
    d.update(extra or {}); res.append(d)
for L, d in D.groupby('L'):
    te, tr = d[d.test], d[~d.test]
    f = lambda z: z[z.a.between(.825, .98)]; add(f'{L}|ALL|.825-.98', 'P1_floor_hit_minus_ask', f(te), f(tr))
    f = lambda z: z[(z.side == 'NO') & z.a.between(.85, .98)]; add(f'{L}|NO|.85-.98', 'P2_NO_chalk', f(te), f(tr))
    f = lambda z: z[(z.side == 'YES') & z.a.between(.70, .90)]; add(f'{L}|YES|.70-.90', 'P3_YES_mid', f(te), f(tr))
    x = te[te.a >= .70]; r = cboot(brier(x.a - .011, x.y.values) - brier(x.a, x.y.values), x.g)
    res.append(dict(cell=f'{L}|ALL|>=.70', stat='P4_dBrier_ask-0.011', est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games'], thin=bool(r['n'] < 30)))
BANDS = [(.50, .70), (.70, .825), (.825, .90), (.90, .981)]
for (ser, side), d in D.groupby(['ser', 'side']):
    te, tr = d[d.test], d[~d.test]
    for lo, hi in BANDS:
        sel = lambda z: z[(z.a >= lo) & (z.a < hi)]; add(f'{ser}|{side}|{lo:.3f}-{min(hi, .98):.3f}', 'grid_hit_minus_ask', sel(te), sel(tr))
R = pd.DataFrame(res); ok = R.est.notna(); R['p_holm'] = np.nan; R.loc[ok, 'p_holm'] = holm(R.loc[ok, 'p'].values)
R.to_csv(os.path.join(OUTD, 'results.csv'), index=False); json.dump(meta, open(os.path.join(OUTD, 'meta.json'), 'w'), indent=1)
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 300)
print(json.dumps(meta, indent=1)); print(R[['cell', 'stat', 'est', 'lo', 'hi', 'n', 'n_games', 'hit_over_ask', 'r_c', 'train_est', 'p_holm', 'thin']].round(3).to_string())
