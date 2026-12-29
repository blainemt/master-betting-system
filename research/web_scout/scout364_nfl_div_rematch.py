# scout364: NFL same-season divisional rematches at game level (ATS carry-over, revenge, totals). Read-only, exploratory.
import math, numpy as np, pandas as pd
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
d=pd.read_csv('data/raw/nfl_games.csv',low_memory=False)
d=d[(d.season>=2006)&(d.game_type=='REG')&d.result.notna()&d.spread_line.notna()&d.total_line.notna()&(d.div_game==1)].copy()
d['pts']=d.away_score+d.home_score; d['tres']=d.pts-d.total_line; d['hats']=d.result-d.spread_line
d['pair']=d.apply(lambda r:'-'.join(sorted([r.away_team,r.home_team])),axis=1)
d=d.sort_values(['season','week'])
rows=[]
for (s,p),g in d.groupby(['season','pair']):
    if len(g)!=2: continue
    a,b=g.iloc[0],g.iloc[1]
    t=a.home_team  # reference team = game-1 home team
    ats1=a.hats   # t's cover margin in game 1 (t home)
    ats2=-b.hats if b.away_team==t else b.hats  # t's cover margin in game 2
    mar1=a.result; spr2=-b.spread_line if b.away_team==t else b.spread_line  # t favored by in g2
    rows.append(dict(season=s,week2=b.week,ats1=ats1,ats2=ats2,mar1=mar1,tres1=a.tres,tres2=b.tres,close2=b.total_line,pts1=a.pts,spr2=spr2))
r=pd.DataFrame(rows); P('same-season div pairs 2006-25',len(r))
def fit(x,y):
    b=np.polyfit(x,y,1); res=y-np.polyval(b,x); se=math.sqrt(np.sum(res**2)/(len(x)-2)/np.sum((x-x.mean())**2)); return b[0],se
for lab,h in [('2006-25',r),('2006-15',r[r.season<=2015]),('2016-25',r[r.season>=2016])]:
    s1,e1=fit(h.ats1.values,h.ats2.values); s2,e2=fit(h.tres1.values,h.tres2.values); s3,e3=fit(h.mar1.values,h.ats2.values)
    P(f'{lab}: n={len(h)} slope ats2~ats1 {s1:+.3f} (se {e1:.3f}) | ats2~margin1 {s3:+.3f} (se {e3:.3f}) | tres2~tres1 {s2:+.3f} (se {e2:.3f})')
# revenge: team lost game 1 by 14+ (flip perspective)
r['loser_ats2']=np.where(r.mar1<0,r.ats2,-r.ats2); r['m']=r.mar1.abs()
for lo,hi in [(0.5,7),(7,14),(14,21),(21,99)]:
    h=r[(r.m>=lo)&(r.m<hi)]
    P(f'game-1 loser (lost by {lo}-{hi}) game-2 ATS margin {h.loser_ats2.mean():+.2f} (se {h.loser_ats2.std()/math.sqrt(len(h)):.2f}) cover% {100*(h.loser_ats2>0).sum()/max((h.loser_ats2!=0).sum(),1):.1f} n={len(h)}')
# totals: game-2 close vs game-1 points
r['g1_over']=r.tres1>0
for lab,h in [('game1 went over',r[r.tres1>0]),('game1 went under',r[r.tres1<0]),('game1 over by 10+',r[r.tres1>=10]),('game1 under by 10+',r[r.tres1<=-10])]:
    P(f'{lab}: game-2 total res {h.tres2.mean():+.2f} (se {h.tres2.std()/math.sqrt(len(h)):.2f}) over% {100*(h.tres2>0).sum()/max((h.tres2!=0).sum(),1):.1f} n={len(h)}')
P('all div games 2006-25 total res',round(d.tres.mean(),2),'(se',round(d.tres.std()/math.sqrt(len(d)),2),') n',len(d),'| week>=13:',round(d[d.week>=13].tres.mean(),2),'(se',round(d[d.week>=13].tres.std()/math.sqrt((d.week>=13).sum()),2),') n',int((d.week>=13).sum()))
nd=pd.read_csv('data/raw/nfl_games.csv',low_memory=False); nd=nd[(nd.season>=2006)&(nd.game_type=='REG')&nd.result.notna()&nd.total_line.notna()&(nd.div_game==0)]
nd_t=nd.away_score+nd.home_score-nd.total_line
P('non-div games total res',round(nd_t.mean(),2),'(se',round(nd_t.std()/math.sqrt(len(nd)),2),') n',len(nd),'| week>=13:',round(nd_t[nd.week>=13].mean(),2), 'n',int((nd.week>=13).sum()))
open('research/web_scout/scout364_nfl_div_rematch.out.txt','w').write('\n'.join(out)+'\n')

P('\n-- div vs non-div total residual by era and phase (REG, 2006-25)')
a=pd.read_csv('data/raw/nfl_games.csv',low_memory=False); a=a[(a.season>=2006)&(a.season<=2025)&(a.game_type=='REG')&a.result.notna()&a.total_line.notna()].copy()
a['tres']=a.away_score+a.home_score-a.total_line
for lab,(s0,s1) in [('2006-15',(2006,2015)),('2016-25',(2016,2025)),('2021-25',(2021,2025))]:
    for ph,wk in [('wk1-12',(1,12)),('wk13-18',(13,18))]:
        h=a[a.season.between(s0,s1)&a.week.between(*wk)]
        dv=h[h.div_game==1].tres; nv=h[h.div_game==0].tres
        diff=nv.mean()-dv.mean(); se=math.sqrt(nv.var()/len(nv)+dv.var()/len(dv))
        P(f'{lab} {ph}: div {dv.mean():+.2f} (n{len(dv)}) over% {100*(dv>0).sum()/max((dv!=0).sum(),1):.1f} | non-div {nv.mean():+.2f} (n{len(nv)}) over% {100*(nv>0).sum()/max((nv!=0).sum(),1):.1f} | gap {diff:+.2f} (se {se:.2f})')
open('research/web_scout/scout364_nfl_div_rematch.out.txt','w').write('\n'.join(out)+'\n')

