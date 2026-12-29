
import pandas as pd, numpy as np
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv')
g=g[(g.game_type=='REG')].dropna(subset=['home_score','spread_line','home_coach','away_coach']).copy().sort_values(['season','week'])
g['res']=g.home_score-g.away_score; g['hcov']=g.res-g.spread_line; g['tres']=g.home_score+g.away_score-g.total_line
# team-game long
H=pd.DataFrame({'season':g.season,'week':g.week,'team':g.home_team,'coach':g.home_coach,'cov':g.hcov,'spr':g.spread_line,'tres':g.tres})
A=pd.DataFrame({'season':g.season,'week':g.week,'team':g.away_team,'coach':g.away_coach,'cov':-g.hcov,'spr':-g.spread_line,'tres':g.tres})
T=pd.concat([H,A]).sort_values(['team','season','week']).reset_index(drop=True)
T['prev_coach']=T.groupby('team').coach.shift(1); T['prev_season']=T.groupby('team').season.shift(1)
T['change']=(T.coach!=T.prev_coach)&T.prev_coach.notna()
T['midseason']=T.change&(T.season==T.prev_season)
T['newyear']=T.change&(T.season!=T.prev_season)
# game index under current coach within season
T['stint']=(T.coach!=T.prev_coach).groupby(T.team).cumsum()
T['g_in']=T.groupby(['team','stint']).cumcount()+1
# for new-year coaches, games 1-4 of season; for interim, games 1,2-4
T=T[T.season>=2006]
T['era']=np.select([T.season<=2015,T.season<=2020],['2006-15','2016-20'],'2021-26')
def show(lab,d):
    n=len(d); 
    if n==0: return
    print(f"{lab:34s} n={n:4d} ATSres={d['cov'].mean():+.2f} se={d['cov'].std()/np.sqrt(n):.2f} cover%={(d['cov']>0).mean():.3f} totres={d.tres.mean():+.2f}")
first_new=T[T.newyear].index
# rows for new coach first season games 1-4
T['newcoach_season']=T.groupby(['team','season']).newyear.transform('max')
for era,d in T.groupby('era'):
    show(f'{era} new HC season, games 1-4', d[(d.newcoach_season)&(d.week<=4)])
    show(f'{era} new HC season, weeks 5-18', d[(d.newcoach_season)&(d.week>4)])
    show(f'{era} interim game 1', d[d.midseason])
    # games 2-5 for interim stints
    ints=d.groupby(['team','season']).apply(lambda x: x.midseason.any())
    show(f'{era} interim games 2+', d[(d.g_in>=2)&d.set_index(['team','season']).index.isin(ints[ints].index)&(d.stint>d.groupby(['team','season']).stint.transform('min'))])
show('ALL interim game 1 2006-26', T[T.midseason])
print('interim list recent:', T[T.midseason&(T.season>=2021)][['season','week','team','coach','prev_coach','cov']].to_string(index=False))


print('--- new-HC teams weeks 5-18 by season')
d=T[(T.newcoach_season)&(T.week>4)]
print(d.groupby('season')['cov'].agg(['count','mean']).round(2).T.to_string())
p=d[d.season<=2025]; print('pooled 2006-25 n=%d ATS %+.2f se %.2f'%(len(p),p['cov'].mean(),p['cov'].std()/np.sqrt(len(p))))
q=d[d.season==2026]; print('2026 n=%d ATS %+.2f se %.2f teams %s'%(len(q),q['cov'].mean(),q['cov'].std()/np.sqrt(max(1,len(q))),sorted(q.team.unique())))
# favorite vs dog split for new HC wk5+
for lab,m in [('as fav',p.spr>0),('as dog',p.spr<0)]:
    x=p[m]; print(lab,'n=%d ATS %+.2f se %.2f'%(len(x),x['cov'].mean(),x['cov'].std()/np.sqrt(len(x))))

