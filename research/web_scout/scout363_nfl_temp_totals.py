# scout363: NFL game-day temperature vs closing total (and #52 margin), real temp from nflverse games file. Read-only, exploratory.
import math, numpy as np, pandas as pd
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
d=pd.read_csv('data/raw/nfl_games.csv',low_memory=False)
d=d[(d.season>=2006)&d.total_line.notna()&d.result.notna()&(d.game_type=='REG')]
d['pts']=d.away_score+d.home_score; d['tres']=d.pts-d.total_line; d['over']=(d.pts>d.total_line).astype(float); d.loc[d.pts==d.total_line,'over']=np.nan
d['mres']=d.result+d.spread_line*0  # result = home margin; spread_line = home favored by
d['ats']=d.result-d.spread_line
out_=d[d.roof.isin(['outdoors','open'])&d.temp.notna()].copy()
P('outdoor/open REG games 2006-25 with temp',len(out_),'| dome/closed',int(d.roof.isin(['dome','closed']).sum()), '| temp missing outdoors',int((d.roof.isin(['outdoors','open'])&d.temp.isna()).sum()))
P('season range with temp',out_.season.min(),out_.season.max())
def row(lab,h):
    if len(h)<20: return
    P(f'{lab:38s} n={len(h):4d} total_res {h.tres.mean():+.2f} (se {h.tres.std()/math.sqrt(len(h)):.2f}) over% {100*h.over.mean():.1f} | mean close {h.total_line.mean():.1f}')
bins=[(-50,20),(20,32),(32,45),(45,60),(60,75),(75,120)]
for lo,hi in bins: row(f'temp [{lo},{hi})F all',out_[(out_.temp>=lo)&(out_.temp<hi)])
P('-- wind < 15 mph only')
calm=out_[out_.wind.fillna(0)<15]
for lo,hi in bins: row(f'temp [{lo},{hi})F wind<15',calm[(calm.temp>=lo)&(calm.temp<hi)])
P('-- by era, temp < 32F, wind<15')
for a,b in [(2006,2012),(2013,2019),(2020,2025)]:
    row(f'{a}-{b} temp<32 wind<15',calm[(calm.temp<32)&calm.season.between(a,b)])
    row(f'{a}-{b} temp>=45 wind<15',calm[(calm.temp>=45)&calm.season.between(a,b)])
P('-- does the close move with temperature? mean close by temp (Dec-Jan games)')
dj=out_[pd.to_datetime(out_.gameday).dt.month.isin([12,1])]
for lo,hi in bins: 
    h=dj[(dj.temp>=lo)&(dj.temp<hi)]
    if len(h)>=20: P(f'  Dec-Jan temp [{lo},{hi}) n={len(h)} close {h.total_line.mean():.1f} pts {h.pts.mean():.1f} res {h.tres.mean():+.2f} (se {h.tres.std()/math.sqrt(len(h)):.2f})')
P('-- dome-team visitor at <=32F outdoor game: visitor ATS (away cover margin = -(result - spread_line))')
domes=set(d[d.roof.isin(['dome','closed'])].groupby('home_team').size().loc[lambda s:s>40].index)
P('dome/closed home teams (40+ such home games):',sorted(domes))
c=out_[(out_.temp<=32)&out_.away_team.isin(domes)]
c2=out_[(out_.temp<=32)&~out_.away_team.isin(domes)]
for lab,h in [('dome visitor at <=32F',c),('non-dome visitor at <=32F',c2)]:
    am=-(h.ats); P(f'{lab}: n={len(h)} away ATS margin {am.mean():+.2f} (se {am.std()/math.sqrt(len(h)):.2f}) away cover% {100*(am>0).sum()/max((am!=0).sum(),1):.1f}')
open('research/web_scout/scout363_nfl_temp_totals.out.txt','w').write('\n'.join(out)+'\n')
