# scout230: CBB margin-residual sd and mean by conference vs non-conference (tests #150 COOPER conference part); read-only, exploratory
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
d['conf']=(d.home_conference==d.away_conference)&d.home_conference.notna()
d['neu']=d.neutral.fillna(False).astype(bool)
d['grp']=np.where(d.conf,'conference',np.where(d.neu,'noncon-neutral','noncon-home'))
d['big']=d.home_spread.abs()>=10
sd0=d.r.std(); P('games',len(d),'pooled sd',round(sd0,2),'conf share',round(d.conf.mean(),3))
for gname,x in d.groupby('grp'):
    P(f'== {gname} n={len(x)} sd {x.r.std():.2f} mean home resid {x.r.mean():+.2f} (se {x.r.std()/np.sqrt(len(x)):.2f}) mean fav resid {x.fav_res.mean():+.2f}; sd by season: '+', '.join(f'{ss}:{xs.r.std():.2f}' for ss,xs in x.groupby('season')))
    for b,xb in x.groupby('big'):
        P(f'     |spread|{">=10" if b else "<10"} n={len(xb)} sd {xb.r.std():.2f} fav-10 emp {(xb.fav_res>-10).mean()*100:.1f}% dog+10 emp {(xb.fav_res<10).mean()*100:.1f}% vs N(pooled) {Phi(10/sd0)*100:.1f}%; kurt {xb.r.kurt():.2f}')
tr=d[d.season<=2025]; te=d[d.season>=2026]
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return -(y*np.log(p)+(1-y)*np.log(1-p)).mean()
s_tr=tr.r.std(); sg=tr.groupby('grp').r.std(); mg=tr.groupby('grp').fav_res.mean()
P('train sd by grp',sg.round(2).to_dict(),'train fav mean by grp',mg.round(2).to_dict())
for k in [6,8,10,12]:
    yk=(te.fav_res>-k).astype(int).values; yd=(te.fav_res<k).astype(int).values
    sgt=te.grp.map(sg).values; mgt=te.grp.map(mg).values
    pk=np.full(len(te),Phi(k/s_tr)); pg=np.array([Phi(k/s) for s in sgt]); pgm=np.array([Phi((k+m)/s) for s,m in zip(sgt,mgt)]); pgd=np.array([Phi((k-m)/s) for s,m in zip(sgt,mgt)])
    P(f'  holdout 2026-27 k={k} n={len(te)}: fav LL pooled {ll(pk,yk):.5f} grp-sd {ll(pg,yk):.5f} grp-sd+mean {ll(pgm,yk):.5f} | dog LL pooled {ll(pk,yd):.5f} grp-sd {ll(pg,yd):.5f} grp-sd+mean {ll(pgd,yd):.5f}')
for gname,x in te.groupby('grp'):
    P(f'  holdout {gname} n={len(x)} sd {x.r.std():.2f} fav-10 {(x.fav_res>-10).mean()*100:.1f}% dog+10 {(x.fav_res<10).mean()*100:.1f}%')

P('-- holdout 2026-27 by grp x |spread|>=10')
for (gname,b),x in te.groupby(['grp','big']):
    P(f'  {gname} big={b} n={len(x)} sd {x.r.std():.2f} fav-10 {(x.fav_res>-10).mean()*100:.1f}% dog+10 {(x.fav_res<10).mean()*100:.1f}% fav-6 {(x.fav_res>-6).mean()*100:.1f}%')
open('research/web_scout/scout230_cbb_sigma_conf.out.txt','w').write('\n'.join(out)+'\n')
