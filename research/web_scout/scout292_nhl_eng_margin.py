"""scout-2026-12-10-292: NHL final-margin shape vs independent Poisson (empty-net goal distortion).
Read-only. Input: data/projection_cache/nhl_situ/team_games.pkl (small pkl). Exploratory, in-sample team strengths."""
import pandas as pd, numpy as np
from scipy.stats import poisson
d=pd.read_pickle('data/projection_cache/nhl_situ/team_games.pkl')
h=d[d.home].copy().reset_index(drop=True)
h['won']=h.gf>h.ga; h['xot']=h.ot|h.so
h['rh']=h.gf-((h.xot)&(h.won)).astype(int); h['ra']=h.ga-((h.xot)&(~h.won)).astype(int)
print('games',len(h),'seasons',h.season.value_counts().sort_index().to_dict())
rows=[]; k=np.arange(16); M=np.subtract.outer(k,k); T=np.add.outer(k,k)+np.eye(16)
for s,g in h.groupby('season'):
    teams=sorted(set(g.team)|set(g.opp)); ix={t:i for i,t in enumerate(teams)}
    a=np.ones(len(teams)); de=np.ones(len(teams)); hi=g.team.map(ix).values; ai=g.opp.map(ix).values
    yh=g.rh.values.astype(float); ya=g.ra.values.astype(float); mu=(yh.sum()+ya.sum())/(2*len(g)); hf=1.0
    for it in range(200):
        lh=mu*hf*a[hi]*de[ai]; la=mu*a[ai]*de[hi]
        for t in range(len(teams)):
            a[t]=(yh[hi==t].sum()+ya[ai==t].sum())/((lh[hi==t]/a[t]).sum()+(la[ai==t]/a[t]).sum())
        lh=mu*hf*a[hi]*de[ai]; la=mu*a[ai]*de[hi]
        for t in range(len(teams)):
            de[t]=(ya[hi==t].sum()+yh[ai==t].sum())/((la[hi==t]/de[t]).sum()+(lh[ai==t]/de[t]).sum())
        lh=mu*hf*a[hi]*de[ai]; hf*=yh.sum()/lh.sum()
    lh=mu*hf*a[hi]*de[ai]; la=mu*a[ai]*de[hi]
    for x,y in zip(lh,la):
        J=np.outer(poisson.pmf(k,x),poisson.pmf(k,y)); ph=J[M>0].sum(); pa=J[M<0].sum(); fh=ph>=pa
        rows.append(dict(tie=np.trace(J),pm1=J[np.abs(M)==1].sum()+np.trace(J),pm2=J[np.abs(M)==2].sum(),pm3=J[np.abs(M)>=3].sum(),
          pfav2=J[M>=2].sum() if fh else J[M<=-2].sum(),pfavwin=max(ph,pa)/(ph+pa),po45=J[T>4.5].sum(),fav_h=fh))
P=pd.concat([pd.DataFrame(rows),h[['season','gf','ga','xot','en_gf','en_ga']]],axis=1)
am=(P.gf-P.ga).abs(); fm=np.where(P.fav_h,P.gf-P.ga,P.ga-P.gf); fen=np.where(P.fav_h,P.en_gf,P.en_ga)
ne=((P.gf-P.en_gf)-(P.ga-P.en_ga)).abs()
P['a_tie']=P.xot; P['a_m1']=am==1; P['a_m2']=am==2; P['a_m3']=am>=3; P['ne_m1']=ne==1; P['ne_m2']=ne==2
P['a_fav2']=fm>=2; P['pdog15']=1-P.pfav2; P['adog15']=~P.a_fav2; P['a_o45']=(P.gf+P.ga)>4.5
pd.set_option('display.width',200)
c=['tie','a_tie','pm1','a_m1','ne_m1','pm2','a_m2','ne_m2','pm3','a_m3']
print('Final |margin| shares (m1 includes OT/SO games): model vs actual vs actual-without-ENG'); print(P.groupby('season')[c].mean().round(3)); print('ALL',P[c].mean().round(4).to_dict())
for name,m,act,bins in [('dog+1.5','pdog15','adog15',[0,.6,.7,.75,.8,1]),('over4.5','po45','a_o45',[0,.6,.7,.75,.8,1]),('fav-1.5 by fav win p','pfav2','a_fav2',None)]:
    b=pd.cut(P.pfavwin,[.5,.55,.6,.65,1]) if bins is None else pd.cut(P[m],bins)
    print(name); print(P.groupby(b,observed=True).agg(n=(m,'size'),model=(m,'mean'),actual=(act,'mean')).round(3))
print('fav won by 2+:',int((fm>=2).sum()),'with >=1 fav ENG:',int(((fm>=2)&(fen>=1)).sum()),'margin<=1 without fav ENG:',int(((fm>=2)&(fm-fen<=1)).sum()))
print('ENG per game by season',(P.en_gf+P.en_ga).groupby(P.season).mean().round(3).to_dict())
