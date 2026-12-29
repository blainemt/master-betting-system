# scout242: CBB totals vs book close by season-phase: is the Nov-Dec under lean (2026-27 Malter 52-54% unders; Kalshi #241) a recurring early-season pattern? read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet')
agg=cl.groupby('game_id',as_index=False).agg(total=('total','median'))
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(agg,on='game_id').dropna(subset=['total'])
dc=[c for c in ['start_utc','date','game_date','start_date','commence_time','start_time'] if c in d.columns]
P('date col',dc[:1],'seasons',sorted(d.season.unique().tolist()))
d['dt']=pd.to_datetime(d[dc[0]],utc=True,errors='coerce')
d['t']=(d.home_score+d.away_score)-d.total
d=d[d.t!=0]
d['under']=(d.t<0).astype(int)
d['mon']=d.dt.dt.month
ph={11:'1 Nov',12:'2 Dec',1:'3 Jan',2:'4 Feb',3:'5 Mar',4:'5 Mar'}
d['ph']=d.mon.map(ph)
P('max date',d.dt.max())
for s,x in d.groupby('season'):
    row=[]
    for p,y in x.groupby('ph'):
        if len(y)<100: continue
        row.append(f'{p}: n={len(y)} under {100*y.under.mean():.1f}% resid {y.t.mean():+.2f} (se {y.t.std()/np.sqrt(len(y)):.2f})')
    P(f'season {s}: '+' | '.join(row))
P('pooled seasons before the latest, by phase:')
last=d.season.max(); pr=d[d.season<last]
for p,y in pr.groupby('ph'):
    P(f'  {p}: n={len(y)} under {100*y.under.mean():.1f}% resid {y.t.mean():+.2f} (se {y.t.std()/np.sqrt(len(y)):.2f})')
P('latest season by close-total band (Nov-Dec only):')
x=d[(d.season==last)&d.mon.isin([11,12])]
for b,y in x.groupby(pd.cut(x.total,[0,130,140,150,160,250])):
    P(f'  total {b}: n={len(y)} under {100*y.under.mean():.1f}% resid {y.t.mean():+.2f}')
P('latest season by week (Nov-Dec):')
for w,y in x.groupby(x.dt.dt.isocalendar().week):
    P(f'  iso week {w}: n={len(y)} under {100*y.under.mean():.1f}% resid {y.t.mean():+.2f}')
open('research/web_scout/scout242_cbb_early_unders.out.txt','w').write('\n'.join(out)+'\n')

P('weekly scoring shock test (all seasons): weekly mean total resid vs pure-noise se; daily too')
d['wk']=d.dt.dt.strftime('%G-%V'); d['day']=(d.dt-pd.Timedelta(hours=10)).dt.date
sd_all=d.t.std()
for key in ['wk','day']:
    gg=d.groupby(key).t.agg(['mean','count']); gg=gg[gg['count']>=40]
    z=(gg['mean']-d.t.mean())/(sd_all/np.sqrt(gg['count']))
    P(f'  {key}: units={len(gg)} sd of means {gg["mean"].std():.2f} | mean z^2 {np.mean(z**2):.2f} (1.0 = no shock) | implied shock sd {np.sqrt(max(0,gg["mean"].var()-np.mean(sd_all**2/gg["count"]))):.2f} pts')
P('implication for a total cushion leg: P(under total+15) with sigma=resid sd vs a shifted mean by +/- implied daily shock sd')
from math import erf,sqrt
Phi=lambda z:0.5*(1+erf(z/sqrt(2)))
sig=d[d.season<last].t.std(); P(f'  resid sd (pre-latest) {sig:.2f}; P(within +15) {Phi(15/sig):.3f}')
open('research/web_scout/scout242_cbb_early_unders.out.txt','w').write('\n'.join(out)+'\n')

