# scout228: NBA Q4 vs Q1-3 margin dependence (arXiv 2612.13313 delayed halftime) from pbp_team margin_q3; read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
t=pd.read_pickle('data/nba_factors/team_games.pkl'); p=pd.read_pickle('data/nba_factors/pbp_team.pkl')
d=t.drop(columns=[c for c in p.columns if c in t.columns and c not in ('gid','team')]).merge(p,on=['gid','team']); d=d[(d.home==1)&(d.periods==4)&d.margin_q3.notna()].copy()
d['q4']=d.margin-d.margin_q3
# team-strength proxy: each team's season mean margin excluding this game (home and away rows)
tt=t[t.periods>=4][['gid','team','season','margin']]
g=tt.groupby(['team','season']).margin.agg(['sum','count']).reset_index()
d=d.merge(g,on=['team','season']).rename(columns={'sum':'hs','count':'hn'})
og=g.rename(columns={'team':'opp','sum':'os','count':'on'}); d=d.merge(og,on=['opp','season'])
d['exp']=(d.hs-d.margin)/(d.hn-1)-(d.os+d.margin)/(d.on-1)   # leave-one-out strength diff (no HCA)
d['exp']+= (d.margin-d.exp).mean()  # add mean home edge
d=d[np.isfinite(d.exp)&(d.season<=2025)].copy()
d['e3']=d.margin_q3-0.75*d.exp; d['e4']=d.q4-0.25*d.exp
P('NBA regulation home rows',len(d))
for s,x in d.groupby('season'):
    if len(x)<100: continue
    b=np.polyfit(x.e3,x.e4,1)[0]; braw=np.polyfit(x.margin_q3,x.q4,1)[0]
    P(f'  {s}: n={len(x)} raw slope q4~q3 {braw:+.3f}; strength-adjusted slope {b:+.3f} corr {np.corrcoef(x.e3,x.e4)[0,1]:+.3f}; sd e3 {x.e3.std():.2f} sd e4 {x.e4.std():.2f}')
b=np.polyfit(d.e3,d.e4,1)[0]; P(f'  pooled adj slope {b:+.3f}; full resid sd {(d.margin-d.exp).std():.2f} vs independent-periods sd {np.sqrt(d.e3.var()+d.e4.var()):.2f}')
for lo,hi in [(10,15),(15,20),(20,60)]:
    x=d[(d.e3.abs()>=lo)&(d.e3.abs()<hi)]
    P(f'  |Q3 resid| {lo}-{hi}: n={len(x)} mean Q4 resid in direction of Q3 lead {(np.sign(x.e3)*x.e4).mean():+.2f}')
open('research/web_scout/scout228_nba_q4_reversion.out.txt','w').write('\n'.join(out)+'\n')
