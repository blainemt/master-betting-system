
import pandas as pd, numpy as np
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv')
g=g[(g.game_type=='REG')&(g.season>=2016)&(g.season<=2025)].dropna(subset=['home_score','total_line','spread_line']).copy()
g['tres']=g.home_score+g.away_score-g.total_line
g['hr']=pd.to_numeric(g.gametime.str[:2],errors='coerce')
g['slot']=np.select([g.weekday=='Thursday',g.weekday=='Monday',(g.weekday=='Sunday')&(g.hr>=19)],['TNF','MNF','SNF'],'other')
g=g[g.slot!='TNF']; g['pm']=(g.slot!='other').astype(float)
g['outdoor']=g.roof.isin(['outdoors','open']).astype(float)
g['tl']=g.total_line-g.total_line.mean(); g['absspr']=g.spread_line.abs()
g['late']=(g.week>=10).astype(float)
X=np.column_stack([np.ones(len(g)),g.pm,g.tl,g.outdoor,g.absspr,g.late]); y=g.tres.values
b,res,_,_=np.linalg.lstsq(X,y,rcond=None); e=y-X@b
# cluster-robust by season
XtX=np.linalg.inv(X.T@X); meat=sum(np.outer(X[g.season.values==s].T@e[g.season.values==s],X[g.season.values==s].T@e[g.season.values==s]) for s in g.season.unique())
se=np.sqrt(np.diag(XtX@meat@XtX))
for n,bb,ss in zip(['const','prime','total_line_c','outdoor','abs_spread','week>=10'],b,se): print(f"{n:14s} {bb:+.2f} se {ss:.2f}")
for lab,m in [('total<44',g.total_line<44),('44-47.5',(g.total_line>=44)&(g.total_line<48)),('>=48',g.total_line>=48)]:
    for o in [1,0]:
        d=g[m&(g.outdoor==o)]; a=d[d.pm==1]; c=d[d.pm==0]
        print(f"{lab:8s} outdoor={o} prime n={len(a):3d} {a.tres.mean():+.2f} other n={len(c):4d} {c.tres.mean():+.2f} diff {a.tres.mean()-c.tres.mean():+.2f}")
# first-half proxy unavailable; check scoring by fav/dog
fh=g.spread_line>0
g['fav_pts']=np.where(fh,g.home_score,g.away_score); g['dog_pts']=np.where(fh,g.away_score,g.home_score)
g['fav_exp']=(g.total_line+g.absspr)/2; g['dog_exp']=(g.total_line-g.absspr)/2
for lab,d in [('prime',g[g.pm==1]),('other',g[g.pm==0])]:
    print(lab,'fav pts - implied %+.2f, dog pts - implied %+.2f'%((d.fav_pts-d.fav_exp).mean(),(d.dog_pts-d.dog_exp).mean()))

