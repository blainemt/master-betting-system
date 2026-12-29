
import pandas as pd, numpy as np
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv')
g=g[g.game_type=='REG'].copy(); g=g.sort_values(['season','week'])
g=g.dropna(subset=['home_score','away_score','spread_line'])
# pre-game records
rows=[]
for s,gs in g.groupby('season'):
    rec={}
    for _,r in gs.iterrows():
        h,a=r.home_team,r.away_team
        hw,hl,ht=rec.get(h,(0,0,0)); aw,al,at=rec.get(a,(0,0,0))
        rows.append((r.game_id,(hw+0.5*ht)/max(1,hw+hl+ht),(aw+0.5*at)/max(1,aw+al+at),hw+hl+ht,aw+al+at))
        res=r.home_score-r.away_score
        if res>0: rec[h]=(hw+1,hl,ht); rec[a]=(aw,al+1,at)
        elif res<0: rec[h]=(hw,hl+1,ht); rec[a]=(aw+1,al,at)
        else: rec[h]=(hw,hl,ht+1); rec[a]=(aw,al,at+1)
R=pd.DataFrame(rows,columns=['game_id','hwp','awp','hg','ag'])
g=g.merge(R,on='game_id')
g['res']=g.home_score-g.away_score
g['hcov']=g.res-g.spread_line   # home ATS residual (nflverse: spread_line>0 = home fav)
g['tres']=(g.home_score+g.away_score)-g.total_line
def ml_p(x):
    return np.where(x<0,-x/(-x+100),100/(x+100))
ok=g.home_moneyline.notna()&g.away_moneyline.notna()
ph=ml_p(g.home_moneyline); pa=ml_p(g.away_moneyline)
g['p_home']=np.where(ok,ph/(ph+pa),np.nan)
late=g[(g.week>=15)]
def fav_view(d):
    # orient to favorite by spread
    fh=d.spread_line>0
    out=pd.DataFrame({'fav_cov':np.where(fh,d.hcov,-d.hcov),
      'fav_wp':np.where(fh,d.hwp,d.awp),'dog_wp':np.where(fh,d.awp,d.hwp),
      'fav_p':np.where(fh,d.p_home,1-d.p_home),'fav_win':np.where(fh,d.res>0,d.res<0).astype(float),
      'tie':(d.res==0),'season':d.season.values,'week':d.week.values,'tres':d.tres.values,'spread':d.spread_line.abs().values})
    return out[(d.spread_line!=0).values]
F=fav_view(late)
F['era']=np.where(F.season<=2015,'2006-15' if True else '',np.where(F.season<=2020,'2016-20','2021-25'))
F=F[F.season>=2006]
F['dog_dead']=F.dog_wp<=0.36; F['fav_dead']=F.fav_wp<=0.36
for name,mask in [('all late',F.index==F.index),('dog dead (wp<=.36)',F.dog_dead&~F.fav_dead),('fav dead',F.fav_dead&~F.dog_dead),('wk18 fav wp>=.75',(F.week>=17)&(F.fav_wp>=0.75)&((F.season>=2021)&(F.week==18)|(F.season<2021)&(F.week==17)))]:
    for era,d in F[mask].groupby('era'):
        n=len(d); c=d.fav_cov.mean(); se=d.fav_cov.std()/np.sqrt(n)
        hi=d[d.fav_p>=0.80]
        print(f"{name:24s} {era} n={n:4d} favATSres={c:+.2f} se={se:.2f} cover%={(d.fav_cov>0).mean():.3f}  totres={d.tres.mean():+.2f} | fav_p>=.80 n={len(hi)} win={hi.fav_win.mean():.3f} imp={hi.fav_p.mean():.3f}")
# weeks 1-14 baseline for dog-dead equivalent not applicable; baseline fav ATS weeks 1-14
E=fav_view(g[(g.week<15)&(g.season>=2006)])
E['era']=np.where(E.season<=2015,'2006-15',np.where(E.season<=2020,'2016-20','2021-25'))
for era,d in E.groupby('era'):
    hi=d[d.fav_p>=0.80]; print('wk1-14',era,len(d),f"{d.fav_cov.mean():+.2f}",'fav>=.80',len(hi),f"{hi.fav_win.mean():.3f} vs {hi.fav_p.mean():.3f}")
print('seasons',g.season.min(),g.season.max(), 'last wk', g[g.season==g.season.max()].week.max())


# --- add-on: power de-vig and totals baseline
from scipy.optimize import brentq
def power_p(a,b):
    if np.isnan(a) or np.isnan(b): return np.nan
    k=brentq(lambda k:a**k+b**k-1,0.5,3); return a**k
g['p_home_pow']=[power_p(x,y) for x,y in zip(ph,pa)]
def fv(d):
    fh=d.spread_line>0
    return pd.DataFrame({'season':d.season.values,'week':d.week.values,'dog_wp':np.where(fh,d.awp,d.hwp),'fav_wp':np.where(fh,d.hwp,d.awp),
      'fp':np.where(fh,d.p_home_pow,1-d.p_home_pow),'fw':np.where(fh,d.res>0,d.res<0).astype(float)})[(d.spread_line!=0).values]
A=fv(g[g.season>=2006]); A['late']=A.week>=15; A['dd']=(A.dog_wp<=0.36)&(A.fav_wp>0.36)
for (lab,m) in [('wk1-14 all',~A.late),('late all',A.late),('late dead dog',A.late&A.dd),('late live dog',A.late&~A.dd)]:
  for era,(lo,hi_) in {'2006-20':(2006,2020),'2021-25':(2021,2025)}.items():
    d=A[m&(A.season>=lo)&(A.season<=hi_)&(A.fp>=0.80)]
    print(f"POW {lab:14s} {era} n={len(d):3d} win={d.fw.mean():.3f} pow_imp={d.fp.mean():.3f} gap={d.fw.mean()-d.fp.mean():+.3f} se={np.sqrt(d.fp.mean()*(1-d.fp.mean())/max(1,len(d))):.3f}")
for era,(lo,hi_) in {'2006-15':(2006,2015),'2016-20':(2016,2020),'2021-25':(2021,2025)}.items():
  for lab,m in [('wk1-14',g.week<15),('wk15+',g.week>=15)]:
    d=g[m&(g.season>=lo)&(g.season<=hi_)].dropna(subset=['total_line'])
    print(f"TOT {era} {lab} n={len(d)} totres={d.tres.mean():+.2f} se={d.tres.std()/np.sqrt(len(d)):.2f} over%={(d.tres>0).mean():.3f}")

