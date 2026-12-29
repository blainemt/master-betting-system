#!/usr/bin/env python3
"""Task 1: why does cal_prob leave NHL points cal_p above hit rate? Read-only. Seed 20261202."""
import sys, json, math, numpy as np, pandas as pd
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT)
from engine import alt_ladder as AL
P=AL.load_params(); rng=np.random.default_rng(20261202)
d=pd.read_parquet(f'{ROOT}/research/mass_search/data/k_legs.parquet')
n=d[(d.league=='nhl')&(d.side=='yes')&d.y.notna()&(d.ask>=0.50)&(d.ask<=0.94)].copy()
print('NHL points YES ask .50-.94 settled:',len(n),'games',n.game.nunique(),'days',n.day.min(),n.day.max())
print('model_p NaN',n.model_p.isna().sum(),'saturated',n.model_p_saturated.sum(),'capped',n.model_p_capped.sum())
n['fee']=np.ceil(0.07*n.ask*(1-n.ask)*100)/100
# production cal_p exactly as in pool.py: cal_prob(mp, ask, 'nhl', 'PROP_player_points', P)
n['cal_p']=[AL.cal_prob(m,a,'nhl','PROP_player_points',P) for m,a in zip(n.model_p,n.ask)]
print('leg_prob cell used:',P['leg_prob']['nhl|prop'])
def boot(x,g,reps=2000):
    gs=n[g].values if isinstance(g,str) else g; u,inv=np.unique(gs,return_inverse=True)
    S=np.bincount(inv,weights=x); N=np.bincount(inv); b=[]
    for _ in range(reps):
        i=rng.integers(0,len(u),len(u)); b.append(S[i].sum()/N[i].sum())
    return float(x.mean()),[float(np.percentile(b,2.5)),float(np.percentile(b,97.5))]
y=n.y.values.astype(float)
out={}
for nm,x in [('hit-ask',y-n.ask.values),('hit-ask-fee',y-n.ask.values-n.fee.values),('hit-model',y-n.model_p.values),('hit-cal_p',y-n.cal_p.values),('cal_p-ask',n.cal_p.values-n.ask.values),('model-ask',n.model_p.values-n.ask.values)]:
    m,ci=boot(x,'game'); out[nm]=(m,ci); print(f'{nm:14s} {m:+.4f} [{ci[0]:+.4f},{ci[1]:+.4f}]')
print('means: hit %.4f ask %.4f model %.4f cal_p %.4f'%(y.mean(),n.ask.mean(),n.model_p.mean(),n.cal_p.mean()))
# identity: cal_p = ask + w*(model-ask) -> check
w=0.35; chk=np.abs(n.cal_p-(w*n.model_p+(1-w)*n.ask))[n.model_p<0.95].max(); print('identity max abs err (model<.95):',chk)
print('rows with model>=.95 -> cal=ask:',int((n.model_p>=0.95).sum()))
# decomposition of (cal_p - hit)
g_ask_hit=n.ask.mean()-y.mean(); g_model_ask=n.model_p.mean()-n.ask.mean()
print(f'\ncal_p - hit = {n.cal_p.mean()-y.mean():+.4f} = (ask-hit {g_ask_hit:+.4f}) + (cal-ask {n.cal_p.mean()-n.ask.mean():+.4f})')
print(f'cal-ask = 0.35*(model-ask) = 0.35*{g_model_ask:+.4f} = {0.35*g_model_ask:+.4f}')
print(f'model - hit = {n.model_p.mean()-y.mean():+.4f}  (model alone is {"above" if n.model_p.mean()>y.mean() else "below"} hit)')
# w needed so mean(cal)=hit : w*(model-ask)=hit-ask
ws=(y.mean()-n.ask.mean())/g_model_ask; print('w that zeroes mean bias:',round(ws,3))
# best w by logloss/Brier on this population
def ll(p): p=np.clip(p,1e-3,1-1e-3); return -np.mean(y*np.log(p)+(1-y)*np.log(1-p))
def br(p): return np.mean((p-y)**2)
W=np.linspace(-0.5,1.5,81)
mp=n.model_p.values; a=n.ask.values
Lb=[br(w*mp+(1-w)*a) for w in W]; Ll=[ll(w*mp+(1-w)*a) for w in W]
print('best w Brier',W[int(np.argmin(Lb))],'best w logloss',W[int(np.argmin(Ll))])
print('Brier ask %.5f model %.5f cal0.35 %.5f w=0.7 %.5f'%(br(a),br(mp),br(n.cal_p.values),br(0.7*mp+0.3*a)))
n.to_pickle('/tmp/nhl_pts_yes.pkl')
