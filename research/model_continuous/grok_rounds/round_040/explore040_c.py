# EXPLORATORY (post-hoc, not preregistered): the preregistered TQ = line − P(under) puts 5.5 and 6.5 lines a full goal apart regardless of price.
# Better scale: Poisson-implied expected total λ such that P(goals <= floor(line)) = devigged P(under).
import sys, json, numpy as np, pandas as pd
from pathlib import Path
from scipy.stats import spearmanr, poisson
from scipy.optimize import brentq
H=Path('.').resolve(); G=H.parent
sys.path.insert(0,str(H)); sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S, tq040
P=S.P.copy(); P['isP']=P.series=='KXNHLPTS'
pp=P[P.isP][['date','gid','pn','y','no_ask']].rename(columns={'y':'yP','no_ask':'aP'}); pa=P[~P.isP][['date','gid','pn','y','no_ask']].rename(columns={'y':'yA','no_ask':'aA'})
pr=pp.merge(pa,on=['date','gid','pn']).drop_duplicates(['date','gid','pn']); pr['yy']=pr.yP*pr.yA; pr['aa']=pr.aP*pr.aA
gp=pr.groupby('gid').agg(yy=('yy','sum'),aa=('aa','sum'),npair=('yy','size')).reset_index(); gp['gid']=gp.gid.astype(str); gp['PR']=gp.yy/gp.aa
GF=S.GF.copy(); GF['gid']=GF.gid.astype(str)
tq=tq040.load(S.GF)
fill=pd.DataFrame(json.load(open('espn_fill_totals.json'))).dropna(subset=['line','over','under']); po=tq040.american_to_p(fill.over); pu=tq040.american_to_p(fill.under); fill['pu']=pu/(po+pu)
allt=pd.concat([tq[['gid','line','pu']],fill[['gid','line','pu']]])
allt['lam']=[brentq(lambda l: poisson.cdf(int(np.floor(ln)),l)-p,1,15) for ln,p in zip(allt.line,allt.pu)]
s=GF.merge(gp,on='gid').merge(allt,on='gid'); s=s[s.npair>=3].dropna(subset=['goals']).reset_index(drop=True)
print('games',len(s),'λ mean %.2f sd %.2f'%(s.lam.mean(),s.lam.std()))
print('ρ(λ, goals) %+.3f; ρ(λ, pair return) %+.3f'%(spearmanr(s.lam,s.goals).statistic,spearmanr(s.lam,s.PR).statistic))
dts=np.array(sorted(s.date.unique())); bd={d:np.flatnonzero(s.date.values==d) for d in dts}; I=np.random.default_rng(4044).integers(0,len(dts),(2000,len(dts)))
B=[];BG=[]
for row in I:
    ii=np.concatenate([bd[d] for d in dts[row]]); ss=s.iloc[ii]; B.append(spearmanr(ss.lam,ss.PR).statistic); BG.append(spearmanr(ss.lam,ss.goals).statistic)
print('ρ(λ, pair return) CI [%+.3f, %+.3f]; ρ(λ, goals) CI [%+.3f, %+.3f]'%(np.percentile(B,2.5),np.percentile(B,97.5),np.percentile(BG,2.5),np.percentile(BG,97.5)))
q=s.lam.quantile(1/3); m=s.lam<=q
print('bottom-third λ: pair return %.3f, goals %.2f vs rest %.3f, %.2f'%(s.yy[m].sum()/s.aa[m].sum(),s.goals[m].mean(),s.yy[~m].sum()/s.aa[~m].sum(),s.goals[~m].mean()))
