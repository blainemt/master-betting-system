#!/usr/bin/env python3
"""Task 1 part 2: regression of (y-ask) on (model-ask), by ask bucket / mtype / date, overround, OOS split at w-fit date. Seed 20261202."""
import sys, numpy as np, pandas as pd
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT)
rng=np.random.default_rng(20261202)
n=pd.read_pickle('/tmp/nhl_pts_yes.pkl'); y=n.y.astype(float)
def gboot(df,f,reps=1000):
    u,inv=np.unique(df.game.values,return_inverse=True); idx=[np.where(inv==i)[0] for i in range(len(u))]; b=[]
    for _ in range(reps):
        s=rng.integers(0,len(u),len(u)); r=np.concatenate([idx[i] for i in s]); b.append(f(df.iloc[r]))
    return f(df),[float(np.percentile(b,2.5)),float(np.percentile(b,97.5))]
def row(lbl,df):
    if len(df)<30: print(lbl,'n',len(df)); return
    f=lambda x:(x.y.astype(float)-x.ask).mean()
    m,ci=gboot(df,f,500)
    print(f'{lbl:22s} n={len(df):4d} g={df.game.nunique():3d} hit={df.y.mean():.3f} ask={df.ask.mean():.3f} model={df.model_p.mean():.3f} cal={df.cal_p.mean():.3f} | hit-ask {m:+.3f} [{ci[0]:+.3f},{ci[1]:+.3f}] cal-hit {df.cal_p.mean()-df.y.mean():+.3f} model-hit {df.model_p.mean()-df.y.mean():+.3f}')
row('ALL',n)
print('-- by ask bucket'); 
for lo,hi in [(.5,.55),(.55,.6),(.6,.7),(.7,.94)]: row(f'ask [{lo},{hi})',n[(n.ask>=lo)&(n.ask<hi)])
print('-- by mtype'); [row(m,n[n.mtype==m]) for m in ('main','alt')]
print('-- by threshold'); [row(f'thr {t}',n[n.threshold==t]) for t in sorted(n.threshold.unique())]
print('-- by period (w=0.35 fit Nov 28 on nights through ~Nov 27)')
row('Nov6-27 (in fit window)',n[n.day<='2026-11-27']); row('Nov28-29 (post-fit)',n[n.day>'2026-11-27'])
print('-- weekly'); n['wk']=pd.to_datetime(n.day).dt.isocalendar().week
for k,g in n.groupby('wk'): row(f'week {k}',g)
# model - ask gap bins
print('-- by model-ask gap'); n['gap']=n.model_p-n.ask
for lo,hi in [(-1,-.08),(-.08,-.04),(-.04,0),(0,.04),(.04,1)]: row(f'gap [{lo},{hi})',n[(n.gap>=lo)&(n.gap<hi)])
# OLS y-ask = a + b*gap (game cluster boot for a,b)
X=np.c_[np.ones(len(n)),n.gap]; t=(y-n.ask).values
beta=np.linalg.lstsq(X,t,rcond=None)[0]
u,inv=np.unique(n.game.values,return_inverse=True); idx=[np.where(inv==i)[0] for i in range(len(u))]; B=[]
for _ in range(1000):
    s=rng.integers(0,len(u),len(u)); r=np.concatenate([idx[i] for i in s]); B.append(np.linalg.lstsq(X[r],t[r],rcond=None)[0])
B=np.array(B); print(f'\nOLS (y-ask)=a+b*(model-ask): a={beta[0]:+.4f} [{np.percentile(B[:,0],2.5):+.4f},{np.percentile(B[:,0],97.5):+.4f}]  b={beta[1]:.3f} [{np.percentile(B[:,1],2.5):.3f},{np.percentile(B[:,1],97.5):.3f}]  (b is the effective model weight; 0.35 is what cal_prob uses; a is the ask overpricing intercept no weight can fix)')
# overround: pair YES with NO on same player/thr/game
yes=n[['game','player','threshold','ask','mtype']]; allk=pd.read_parquet(ROOT+'/research/mass_search/data/k_legs.parquet'); no=allk[(allk.league=='nhl')&(allk.side=='no')][['game','player','threshold','ask']]
print('\nNO side rows: sample'); print(no.head(3).to_string())
