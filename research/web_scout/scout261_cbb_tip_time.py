# scout261: CBB tip time (ET) and day of week vs closing-line residuals (total and home margin), 2024-27 book closes. read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total','home_spread']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(cl[['game_id','total','home_spread']],on='game_id')
t=pd.to_datetime(d.start_utc,utc=True).dt.tz_convert('America/New_York')
d['h']=t.dt.hour+t.dt.minute/60; d['dow']=t.dt.dayofweek
d['tr']=d.home_score+d.away_score-d.total; d['mr']=d.home_score-d.away_score+d.home_spread
d['hb']=pd.cut(d.h,[0,14.99,17.99,19.49,21.49,24],labels=['<3pm','3-6pm','6-7:30pm','7:30-9:30pm','9:30pm+'])
d=d[d.h>=9]
P('games',len(d))
def tab(x,col):
    for b,y in x.groupby(col,observed=True):
        if len(y)<100: continue
        nz=y[y.tr!=0]
        P(f'  {str(b):12s} n={len(y):5d} total resid {y.tr.mean():+5.2f} (se {y.tr.std()/np.sqrt(len(y)):.2f}) over% {100*(nz.tr>0).mean():5.1f} sd {y.tr.std():5.2f} | home margin resid {y.mr.mean():+5.2f} (se {y.mr.std()/np.sqrt(len(y)):.2f}) | under+10 holds {100*(y.tr<10).mean():5.1f}% over-10 holds {100*(y.tr>-10).mean():5.1f}%')
for name,x in (('train <=2025',d[d.season<=2025]),('holdout 2026+',d[d.season>=2026])):
    P(f'== {name} n={len(x)} | tip hour ET'); tab(x,'hb')
    x=x.assign(wk=np.where(x.dow>=5,'Sat/Sun','Mon-Fri')); P('   day type'); tab(x,'wk')
open('research/web_scout/scout261_cbb_tip_time.out.txt','w').write('\n'.join(out)+'\n')
