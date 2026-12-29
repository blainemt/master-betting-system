# scout325: CBB multi-team-event (MTE / holiday tournament) fatigue. Neutral-site games where teams are playing their 2nd or
# 3rd game in ~3 days: do totals run under vs the close, and does the more-tired team (played yesterday vs rested) fail to cover?
# read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread','total']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy()
g['t']=pd.to_datetime(g.start_utc,utc=True); g['day']=g.t.dt.tz_convert('US/Eastern').dt.normalize()
long=pd.concat([g[['game_id','season','day','home_id']].rename(columns={'home_id':'team'}),g[['game_id','season','day','away_id']].rename(columns={'away_id':'team'})]).sort_values(['team','day'])
long['prev']=long.groupby(['team','season']).day.shift(1); long['prev2']=long.groupby(['team','season']).day.shift(2)
long['rest']=(long.day-long.prev).dt.days; long['g3']=((long.day-long.prev2).dt.days<=3).astype(int)+1  # games in last ~4 days incl this one: 2 if prev2 within 3 days -> 3rd game
long['g3']=np.where(long.rest<=2,np.where((long.day-long.prev2).dt.days<=4,3,2),1)
d=g.merge(cl[['game_id','home_spread','total']],on='game_id')
for side in ('home','away'):
    x=long.rename(columns={'team':f'{side}_id','rest':f'rest_{side[0]}','g3':f'n_{side[0]}'})[['game_id',f'{side}_id',f'rest_{side[0]}',f'n_{side[0]}']]
    d=d.merge(x,on=['game_id',f'{side}_id'],how='left')
d['tr']=d.home_score+d.away_score-d.total; d['hr']=(d.home_score-d.away_score)+d.home_spread
d['mo']=d.t.dt.tz_convert('US/Eastern').dt.month
nz=d[d.neutral.fillna(False).astype(bool)&d.mo.isin([11,12])]
P('neutral Nov-Dec games with closes:',len(nz),'seasons',sorted(nz.season.unique().tolist()))
def rep(x,lbl,col='tr'):
    if len(x)<50: P(f'    {lbl:46s} n={len(x)} (too few)'); return
    P(f'    {lbl:46s} n={len(x):5d} {col} {x[col].mean():+5.2f} (se {x[col].std()/np.sqrt(len(x)):.2f}) total {x.total.mean():6.1f}')
for name,sm in (('train 2024-26',nz.season<=2026),('2026-27 so far',nz.season>=2027)):
    x=nz[sm]; P(f'== {name}: totals vs close')
    rep(x[(x.n_h==1)&(x.n_a==1)],'both teams rested (no game in last 2 days)')
    rep(x[(x.n_h==2)&(x.n_a==2)],'both on 2nd game in ~2 days')
    rep(x[(x.n_h==3)&(x.n_a==3)],'both on 3rd game in ~4 days')
    rep(x[(x.n_h>=2)&(x.n_a>=2)],'both on 2nd+ game')
    # asymmetric: one team on 2nd+ game, other rested
    m1=(x.n_h>=2)&(x.n_a==1); m2=(x.n_a>=2)&(x.n_h==1)
    y=pd.concat([x[m1].assign(tr_t=x[m1].hr,sp=x[m1].home_spread),x[m2].assign(tr_t=-x[m2].hr,sp=-x[m2].home_spread)])
    rep(y,'tired team vs rested team: tired-team ATS resid','tr_t')
    rep(y[y.sp<0],'  tired team favored','tr_t'); rep(y[y.sp>0],'  tired team underdog','tr_t')
    rep(pd.concat([x[m1],x[m2]]),'tired-vs-rested games: totals')
P('== season split, both on 2nd+ game, totals')
for s in sorted(nz.season.unique()):
    x=nz[(nz.season==s)&(nz.n_h>=2)&(nz.n_a>=2)]; rep(x,f'season {s}')
P('== non-neutral reference: home team on 2nd game in 2 days (rare)')
nn=d[~d.neutral.fillna(False).astype(bool)]; rep(nn[(nn.n_h>=2)|(nn.n_a>=2)],'non-neutral, any team on 2nd+ game in ~2 days')
open('research/web_scout/scout325_cbb_mte_fatigue.out.txt','w').write('\n'.join(out)+'\n')
