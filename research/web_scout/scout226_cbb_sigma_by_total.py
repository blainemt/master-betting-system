# scout226: CBB margin-residual sd as a function of the close total (tests #150 COOPER scoring-environment sigma); read-only, exploratory
import pandas as pd, numpy as np
from math import erf, sqrt
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
Phi=lambda z:0.5*(1+erf(z/sqrt(2)))
cl=pd.read_parquet('data/cbb/closing_lines.parquet')
agg=cl.groupby('game_id',as_index=False).agg(home_spread=('home_spread','median'),total=('total','median'))
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(agg,on='game_id').dropna(subset=['home_spread','total'])
d['r']=(d.home_score-d.away_score)+d.home_spread
d['fav_res']=np.where(-d.home_spread>=0,d.r,-d.r)
sd0=d.r.std(); P('games',len(d),'pooled sd',round(sd0,2))
d['tb']=pd.cut(d.total,[0,130,138,146,154,250],labels=['<130','130-138','138-146','146-154','154+'])
fit=np.polyfit(d.total,d.r**2,1); P(f'  linear fit E[r^2] = {fit[1]:.1f} + {fit[0]:.3f}*total')
for b,x in d.groupby('tb',observed=True):
    s=x.r.std()
    P(f'== total {b} n={len(x)} sd {s:.2f} (ratio to pooled {s/sd0:.3f}); sd by season: '+', '.join(f'{ss}:{xs.r.std():.2f}' for ss,xs in x.groupby('season')))
    P(f'     fav-10 cushion emp {(x.fav_res>-10).mean()*100:.1f}% vs N(pooled sd) {Phi(10/sd0)*100:.1f}% vs N(bucket sd) {Phi((10+x.fav_res.mean())/s)*100:.1f}%; dog+10 emp {(x.fav_res<10).mean()*100:.1f}% vs N(pooled) {Phi(10/sd0)*100:.1f}%')
# out-of-sample: fit sd-by-total on 2024-25, score 2026+2027 log loss of fav-10 cushion: pooled-sd vs total-scaled sd
tr=d[d.season<=2025]; te=d[d.season>=2026]
f2=np.polyfit(tr.total,tr.r**2,1); s_tr=tr.r.std()
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return -(y*np.log(p)+(1-y)*np.log(1-p)).mean()
y=(te.fav_res>-10).astype(int).values
p_pool=np.array([Phi(10/s_tr)]*len(te)); sdt=np.sqrt(np.clip(f2[1]+f2[0]*te.total.values,20,400)); p_tot=np.array([Phi(10/s) for s in sdt])
P(f'  holdout 2026-27 n={len(te)}: fav-10 hit {y.mean()*100:.1f}%; logloss pooled {ll(p_pool,y):.5f} vs total-scaled {ll(p_tot,y):.5f}; fit E[r^2]={f2[1]:.1f}+{f2[0]:.3f}*total')
for k in [6,8,10,12]:
    yk=(te.fav_res>-k).astype(int).values; yd=(te.fav_res<k).astype(int).values
    pk=np.array([Phi(k/s_tr)]*len(te)); pt=np.array([Phi(k/s) for s in sdt])
    P(f'    k={k}: fav LL pooled {ll(pk,yk):.5f} total {ll(pt,yk):.5f} | dog LL pooled {ll(pk,yd):.5f} total {ll(pt,yd):.5f}')
open('research/web_scout/scout226_cbb_sigma_by_total.out.txt','w').write('\n'.join(out)+'\n')
