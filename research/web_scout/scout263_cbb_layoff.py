# scout263: CBB layoffs (exam/holiday breaks). Do games where a team returns from 7+ days off run under the close total ("rusty shooting"),
# and does the rested-vs-rusty gap move the ATS residual? read-only, exploratory. Excludes each team's first game of the season.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['t']=pd.to_datetime(g.start_utc,utc=True)
long=pd.concat([g[['game_id','season','t','home_id']].rename(columns={'home_id':'team'}),g[['game_id','season','t','away_id']].rename(columns={'away_id':'team'})]).sort_values('t')
long['rest']=long.groupby(['season','team']).t.diff().dt.total_seconds()/86400
rest=long.set_index(['game_id','team']).rest
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total','home_spread']).sort_values('priority').drop_duplicates('game_id')
d=g.merge(cl[['game_id','total','home_spread']],on='game_id')
d['hr']=[rest.get((a,b),np.nan) for a,b in zip(d.game_id,d.home_id)]; d['ar']=[rest.get((a,b),np.nan) for a,b in zip(d.game_id,d.away_id)]
d=d.dropna(subset=['hr','ar'])
d['tr']=d.home_score+d.away_score-d.total; d['mr']=d.home_score-d.away_score+d.home_spread; d['mon']=d.t.dt.month
P('games with both teams past game 1:',len(d))
def row(lbl,y):
    if len(y)<80: P(f'  {lbl:40s} n={len(y)} (too few)'); return
    nz=y[y.tr!=0]
    P(f'  {lbl:40s} n={len(y):5d} total resid {y.tr.mean():+5.2f} (se {y.tr.std()/np.sqrt(len(y)):.2f}) over% {100*(nz.tr>0).mean():5.1f} | under+10 holds {100*(y.tr<10).mean():5.1f}% over-10 holds {100*(y.tr>-10).mean():5.1f}%')
for name,x in (('train <=2025',d[d.season<=2025]),('holdout 2026+',d[d.season>=2026])):
    P(f'== {name} n={len(x)}')
    mx=np.maximum(x.hr,x.ar); mn=np.minimum(x.hr,x.ar)
    row('both teams rest <=4 days',x[mx<=4.5])
    row('one team 7+ days off',x[(mx>=6.5)&(mn<6.5)])
    row('both teams 7+ days off',x[mn>=6.5])
    row('both 7+ off, December only',x[(mn>=6.5)&(x.mon==12)])
    row('both 7+ off, not December',x[(mn>=6.5)&(x.mon!=12)])
    # ATS: rested(<=4) home vs layoff(7+) away and reverse, signed for the team coming off layoff
    lay=x[((x.hr>=6.5)&(x.ar<=4.5))|((x.ar>=6.5)&(x.hr<=4.5))]
    sres=np.where(lay.hr>=6.5,lay.mr,-lay.mr); nz=sres[sres!=0]
    P(f'  ATS: team off 7+ days vs opponent on <=4 days: n={len(lay)} layoff-team resid {sres.mean():+5.2f} (se {sres.std()/np.sqrt(max(len(lay),1)):.2f}) covers {100*(nz>0).mean():5.1f}%')
open('research/web_scout/scout263_cbb_layoff.out.txt','w').write('\n'.join(out)+'\n')
