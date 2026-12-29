# scout269: NBA late-game favorite tilt (Belasen, Belasen & Olbrecht 2025, J Sports Econ, doi 10.1177/15270025251369447: fewer L2M incorrect calls
# for underdogs than favored opponents). Without closing lines on disk, "favorite" = stronger team by leave-one-out season margin (+home edge).
# Test: in games close entering Q4 (|Q3 margin| <= 5), does the stronger team's Q4 margin beat what strength + #228 reversion predict,
# compared with non-close games? read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
t=pd.read_pickle('data/nba_factors/team_games.pkl'); p=pd.read_pickle('data/nba_factors/pbp_team.pkl')
d=t.drop(columns=[c for c in p.columns if c in t.columns and c not in ('gid','team')]).merge(p,on=['gid','team']); d=d[(d.home==1)&d.margin_q3.notna()].copy()
d['q4']=d.margin-d.margin_q3  # includes OT for periods>4
tt=t[t.periods>=4][['gid','team','season','margin']]
g=tt.groupby(['team','season']).margin.agg(['sum','count']).reset_index()
d=d.merge(g,on=['team','season']).rename(columns={'sum':'hs','count':'hn'})
og=g.rename(columns={'team':'opp','sum':'os','count':'on'}); d=d.merge(og,on=['opp','season'])
d['exp']=(d.hs-d.margin)/(d.hn-1)-(d.os+d.margin)/(d.on-1); d['exp']+=(d.margin-d.exp).mean()
d=d[np.isfinite(d.exp)].copy()
# orient to stronger team
s=np.where(d.exp>=0,1,-1); d['E']=d.exp*s; d['M3']=d.margin_q3*s; d['Q4']=d.q4*s; d['M']=d.margin*s; d['reg']=d.periods==4
P('NBA home rows with Q3 margin',len(d),'seasons',sorted(d.season.unique()))
for name,x in (('fit <=2024',d[d.season<=2024]),('check 2025+',d[d.season>=2025])):
    P(f'== {name} n={len(x)}')
    if len(x)<300: continue
    rg=x[x.reg]
    X=np.c_[np.ones(len(rg)),rg.E,rg.M3-0.75*rg.E]; b=np.linalg.lstsq(X,rg.Q4.values,rcond=None)[0]
    P(f'  Q4 (stronger-team view, regulation) ~ const {b[0]:+.2f} + {b[1]:+.3f}*E + {b[2]:+.3f}*(M3-0.75E)')
    x=x.assign(r=x.Q4-(b[0]+b[1]*x.E+b[2]*(x.M3-0.75*x.E)))
    for lo,hi,lbl in [(0,5.5,'|Q3 margin|<=5'),(5.5,10.5,'6-10'),(10.5,99,'11+')]:
        for elo,ehi,el in [(0,3,'E<3'),(3,7,'E 3-7'),(7,99,'E 7+')]:
            y=x[(x.M3.abs()>=lo)&(x.M3.abs()<hi)&(x.E>=elo)&(x.E<ehi)]
            if len(y)<60: continue
            P(f'  {lbl:15s} {el:6s} n={len(y):4d} stronger-team Q4 resid {y.r.mean():+5.2f} (se {y.r.std()/np.sqrt(len(y)):.2f}) OT share {100*(~y.reg).mean():4.1f}%')
    cl=x[x.M3.abs()<=5]; nc=x[x.M3.abs()>5]
    P(f'  close minus not-close resid: {cl.r.mean()-nc.r.mean():+.2f} (se {np.sqrt(cl.r.var()/len(cl)+nc.r.var()/len(nc)):.2f}); close n={len(cl)}')
    # win rate of stronger team in close games where it trails / leads by <=3
    for a,bb,lbl in [(-3,-0.5,'trails 1-3'),(-0.5,0.5,'tied'),(0.5,3,'leads 1-3')]:
        y=x[(x.M3>=a)&(x.M3<=bb)]
        if len(y)>=60: P(f'  stronger team {lbl} after Q3: n={len(y)} wins {100*(y.M>0).mean():.1f}% mean E {y.E.mean():.1f}')
open('research/web_scout/scout269_nba_late_fav_tilt.out.txt','w').write('\n'.join(out)+'\n')
