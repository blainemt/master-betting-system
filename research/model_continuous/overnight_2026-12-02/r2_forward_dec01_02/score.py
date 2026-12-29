"""R2 scorer (frozen per PREREG.md)."""
import json, os, sys, glob, datetime as dt, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H)); from common import *
C = os.path.join(H, 'cache'); est = json.load(open(os.path.join(C, 'event_start.json'))); cd = json.load(open(os.path.join(C, 'candles.json')))
FAM = {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': '3pm', 'KXNBAPRA': 'pra', 'KXNBASTL': 'stl', 'KXNBABLK': 'blk', 'KXNHLPTS': 'nhl_pts', 'KXNHLAST': 'nhl_ast',
       'KXNHLGOAL': 'nhl_goal', 'KXNHLSAVE': 'nhl_save', 'KXNBAGAME': 'ML', 'KXNBASPREAD': 'SPREAD', 'KXNBATOTAL': 'TOTAL', 'KXNBATEAMTOTAL': 'TEAMTOTAL', 'KXNHLGAME': 'ML', 'KXNHLSPREAD': 'SPREAD', 'KXNHLTOTAL': 'TOTAL'}
rows = []; scalar = 0; nocandle = 0
for f in glob.glob(os.path.join(C, 'mk_*.json')):
    s = os.path.basename(f)[3:-5]; lg = 'nba' if s.startswith('KXNBA') else 'nhl'
    for m in json.load(open(f)):
        ev = m['event_ticker']
        if ev not in est: continue
        st, status, gid = est[ev]
        pdate = (dt.datetime.fromtimestamp(st, dt.timezone.utc) - dt.timedelta(hours=8)).date()
        res = m.get('result')
        if res not in ('yes', 'no'): scalar += 1; continue
        cs = [c for c in cd.get(m['ticker'], []) if c['ts'] <= st and c['bid'] is not None and c['ask'] is not None]
        if not cs: nocandle += 1; continue
        c = max(cs, key=lambda c: c['ts']); bid, ask = float(c['bid']), float(c['ask'])
        if not (0 < bid <= ask < 1): continue
        y = 1 if res == 'yes' else 0
        for side, a, yy in (('YES', ask, y), ('NO', 1 - bid, 1 - y)):
            if 0.02 <= a <= 0.98: rows.append(dict(league=lg, fam=FAM[s], main=FAM[s] in ('ML', 'SPREAD', 'TOTAL', 'TEAMTOTAL'), ticker=m['ticker'], side=side, a=a, y=yy, g=ev.split('-')[1], pdate=str(pdate)))
D = pd.DataFrame(rows); D['r'] = (D.y - D.a - fee(D.a)) * 100; D['ha'] = (D.y - D.a) * 100
D.to_parquet(os.path.join(H, 'sides.parquet'))
P = D[D.pdate.isin(['2026-12-01', '2026-12-02'])]; X = D[D.pdate == '2026-11-30']
meta = dict(n_sides=len(D), primary=len(P), nov30=len(X), primary_games=int(P.g.nunique()), nov30_games=int(X.g.nunique()), scalar_markets=scalar, no_candle_markets=nocandle,
            dates=sorted(D.pdate.unique().tolist()))
def cell(d, name, stat='ha'):
    r = cboot(d[stat], d.g); r2 = cboot(d.r, d.g)
    return dict(test=name, n=r['n'], n_games=r['n_games'], n_days=int(d.pdate.nunique()) if len(d) else 0, hit=float(d.y.mean()) if len(d) else None, ask=float(d.a.mean()) if len(d) else None,
                hit_minus_ask=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], r_c=r2['est'], r_lo=r2['lo'], r_hi=r2['hi'], thin=r['n_games'] < 10)
NOCH = P.fam.isin(['pts', '3pm', 'reb', 'ast'])
H_ = []
H_.append(cell(P[P.a >= 0.825], 'H1 all ask>=.825'))
H_.append(cell(P[(P.fam == 'pra') & P.a.between(.70, .98)], 'H2 NBA PRA ask .70-.98'))
H_.append(cell(P[(P.fam == '3pm') & (P.side == 'NO') & P.a.between(.80, .98)], 'H3 NBA 3PM NO ask .80-.98'))
H_.append(cell(P[NOCH & (P.side == 'NO') & P.a.between(.85, .98)], 'H4 NBA NO pts/3pm/reb/ast ask .85-.98'))
H_.append(cell(P[(P.league == 'nhl') & ~P.main & (P.side == 'NO') & P.a.between(.85, .98)], 'H5 NHL props NO ask .85-.98'))
LW = ((P.fam == 'pts') & (P.side == 'YES')) | ((P.fam == '3pm') & (P.side == 'YES')) | ((P.fam == 'reb') & (P.side == 'NO')) | ((P.fam == 'nhl_pts') & (P.side == 'NO'))
H_.append(cell(P[LW & (P.a >= .80)], 'H6 least-wrong set ask>=.80'))
H_.append(cell(P[P.main & (P.a >= .80)], 'H7 main lines ask>=.80'))
q = P[P.a >= .75]
for nm, f in (('dBrier', brier), ('dLogloss', ll)):
    v = f(np.clip(q.a - 0.011, .01, .99), q.y) - f(q.a, q.y); r = cboot(v, q.g)
    H_.append(dict(test=f'H8 MR-19 ask-0.011 vs ask {nm} (ask>=.75)', n=r['n'], n_games=r['n_games'], n_days=int(q.pdate.nunique()), hit_minus_ask=r['est'], lo=r['lo'], hi=r['hi'], p=r['p']))
BANDS = [(.50, .70), (.70, .825), (.825, .90), (.90, .981)]
G = []
for (lg, fam, side), d in P.groupby(['league', 'fam', 'side']):
    for lo, hi in BANDS:
        x = d[(d.a >= lo) & (d.a < hi)]
        if len(x) == 0: continue
        c = cell(x, f'{lg}|{fam}|{side}|{lo:.3f}-{min(hi, .98):.3f}'); c.update(league=lg, fam=fam, side=side, band=f'{lo:.3f}-{min(hi, .98):.3f}'); G.append(c)
allp = [h['p'] for h in H_] + [g['p'] for g in G]; adj = holm(allp)
for h, a in zip(H_, adj[:len(H_)]): h['holm_p'] = float(a)
for g, a in zip(G, adj[len(H_):]): g['holm_p'] = float(a)
meta['holm_family'] = len(allp)
# Nov 30 exposed descriptive, same H1-H7 definitions
XN = []
for nm, d in (('H1', X[X.a >= .825]), ('H3', X[(X.fam == '3pm') & (X.side == 'NO') & X.a.between(.80, .98)]), ('H4', X[X.fam.isin(['pts', '3pm', 'reb', 'ast']) & (X.side == 'NO') & X.a.between(.85, .98)]), ('H7', X[X.main & (X.a >= .80)])):
    XN.append(cell(d, 'Nov30 EXPOSED ' + nm))
pd.DataFrame(H_).to_csv(os.path.join(H, 'tests.csv'), index=False); pd.DataFrame(G).to_csv(os.path.join(H, 'ranking_grid.csv'), index=False); pd.DataFrame(XN).to_csv(os.path.join(H, 'nov30_exposed.csv'), index=False)
json.dump(meta, open(os.path.join(H, 'meta.json'), 'w'), indent=1)
print(json.dumps(meta)); print(pd.DataFrame(H_).round(4).to_string()); print(pd.DataFrame(XN).round(4).to_string())
g = pd.DataFrame(G); print(g[~g.thin].sort_values('hit_minus_ask').round(3)[['test', 'n', 'n_games', 'hit', 'ask', 'hit_minus_ask', 'lo', 'hi', 'r_c', 'holm_p']].to_string())
