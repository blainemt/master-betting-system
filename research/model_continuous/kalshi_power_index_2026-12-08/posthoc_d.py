"""POST-HOC (not in verdict): game-clustered bootstrap SE of the training coefficient b for (d), and effect size in percentage points."""
import numpy as np, pandas as pd, score as S
from lib_kpi import *
import types
P=S.P; ts=S.ts
H=pd.read_pickle(f'{R}/research/model_continuous/nba_highp_recal_2026-12-04/hist_legs.pkl'); H=H[H.p_tc>=.8].copy(); H['gid']=H.gid.astype(str); H['pid']=H.pid.astype(str)
pt=pd.read_csv(f'{DT}/player_team.tsv',sep='\t',dtype=str)
H=H.merge(pt[['gid','pid','team_id']].drop_duplicates(['gid','pid']),on=['gid','pid'])
G=P.drop_duplicates('gid').set_index('gid'); H=H[H.gid.isin(G.index)].copy()
for c,n in (('sbdate','sbdate'),('hid','home_id'),('aid','away_id'),('season','season')): H[c]=H.gid.map(G[n])
H=H[(H.team_id==H.hid)|(H.team_id==H.aid)]; H['opp']=np.where(H.team_id==H.hid,H.aid,H.hid)
tr=H[H.season<=2024]; y=tr.y.values.astype(float); z=logit(tr.p_tc.values); cl=tr.gid.values; u,inv=np.unique(cl,return_inverse=True)
rng=np.random.default_rng(20261203)
print('train legs',len(tr),'games',len(u),'mean y',y.mean().round(4),'mean p',tr.p_tc.mean().round(4))
for v in ('W_D10','M_D10'):
    f=np.array([state_at(ts,r.season,r.team_id,r.sbdate,v)-state_at(ts,r.season,r.opp,r.sbdate,v) for r in tr.itertuples()]); sd=f.std(); X=(f/sd)[:,None]
    b,_=fit_offset(y,z,X); bs=[]
    idxs=[np.where(inv==k)[0] for k in range(len(u))]
    for it in range(300):
        pick=rng.integers(0,len(u),len(u)); ii=np.concatenate([idxs[k] for k in pick]); bs.append(fit_offset(y[ii],z[ii],X[ii])[0][0])
    pp=(sig(z+X@b)-sig(z)).mean()*100
    print(v,'b_std',round(b[0],4),'naive z (legs indep) high; game-clustered boot SE',round(np.std(bs),4),'z_cl',round(b[0]/np.std(bs),2),'sd of f',round(sd,3),'mean shift per +1sd (pp)',round(((sig(z+b[0])-sig(z)).mean())*100,3))
