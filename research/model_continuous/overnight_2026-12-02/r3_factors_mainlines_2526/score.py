"""R3 scorer (frozen per PREREG.md, commit 655b9137f). Uses R1's loader. --dry for code testing on synthetic outcomes."""
import os, sys, math, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(H); sys.path.insert(0, P); sys.path.insert(0, os.path.join(P, 'r1_mainlines_2526'))
from common import *
import score as R1
DRY = '--dry' in sys.argv; R1.DRY = DRY; OUTD = os.path.join(H, 'dry' if DRY else 'out'); os.makedirs(OUTD, exist_ok=True)
W = '/workspace/master-betting/research/gamelines_rebuild_2026_11_04/'
D = R1.load(); D = D[D.side == 'YES'].copy()
G = pd.concat([pd.read_parquet(W + f'{lg}_walkforward_games.parquet').assign(league=lg) for lg in ('nba', 'nhl')]); G = G[G.season == 2025]
G = G.set_index('gid')[['home_rest', 'away_rest', 'home_mean', 'away_mean', 'predicted_pace', 'league']]
D = D.join(G[['home_rest', 'away_rest', 'home_mean', 'away_mean', 'predicted_pace']], on='g')
ish = (D.sel == 'home').astype(float); tr_ = np.minimum(np.where(ish == 1, D.home_rest, D.away_rest), 4); op_ = np.minimum(np.where(ish == 1, D.away_rest, D.home_rest), 4)
D['rest_diff'] = tr_ - op_; D['b2b_diff'] = (tr_ == 1).astype(float) - (op_ == 1).astype(float); D['home'] = ish
D['b2b_count'] = (D.home_rest == 1).astype(float) + (D.away_rest == 1).astype(float); D['abs_margin'] = (D.home_mean - D.away_mean).abs()
pz = D.groupby('league').predicted_pace.transform(lambda s: (s - s.mean()) / (s.std() if s.std() > 0 else 1)); D['pace_z'] = pz
CELLS = [(lg, fam, f) for lg in ('nba', 'nhl') for fam in ('ML', 'SPREAD') for f in ('rest_diff', 'b2b_diff', 'home')] + \
        [('nba', 'TOTAL', f) for f in ('b2b_count', 'abs_margin', 'pace_z')] + [('nhl', 'TOTAL', f) for f in ('b2b_count', 'abs_margin')]
rec = []
for lg, fam, f in CELLS:
    d = D[(D.league == lg) & (D.fam == fam)]; tr, te = d[~d.test], d[d.test]; cell = f'{lg}|{fam}|YES|{f}'
    if len(tr) < 50 or len(te) < 50:
        rec += [dict(cell=cell, stat=st, est=None, lo=None, hi=None, p=1.0, n=0, n_games=0) for st in ('coef_g', 'dBrier', 'dLogloss', 'edge_r_cents')]; continue
    Xtr = np.column_stack([logit(tr.a), tr[f]]); Xte = np.column_stack([logit(te.a), te[f]])
    b0 = logfit(logit(tr.a), tr.y); b1 = logfit(Xtr, tr.y); lo, hi, se = boot_coef(Xtr, tr.y.values, tr.g.values, 2)
    z = b1[2] / se if se > 0 else 0; p = float(2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2)))))
    rec.append(dict(cell=cell, stat='coef_g', est=b1[2], lo=lo, hi=hi, p=p, n=len(tr), n_games=int(tr.g.nunique()), factor_sd=float(tr[f].std())))
    p0 = logpred(b0, logit(te.a)); p1 = logpred(b1, Xte); ya, ga = te.y.values, te.g.values
    for nm, fn in (('dBrier', brier), ('dLogloss', ll)):
        r = cboot(fn(p1, ya) - fn(p0, ya), ga); rec.append(dict(cell=cell, stat=nm, est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games']))
    s = (p1 - te.a - fee(te.a)) > 0; x = te[s]
    r = cboot((x.y - x.a - fee(x.a)) * 100, x.g) if len(x) else dict(est=None, lo=None, hi=None, p=1.0, n=0, n_games=0)
    rec.append(dict(cell=cell, stat='edge_r_cents', est=r['est'], lo=r['lo'], hi=r['hi'], p=r['p'], n=r['n'], n_games=r['n_games']))
R = pd.DataFrame(rec); R['holm_p'] = holm(R.p.fillna(1).values); R.to_csv(os.path.join(OUTD, 'results.csv'), index=False)
pd.set_option('display.width', 250); print(R.round(4).to_string())
