# scout284: CBB heavy-favorite moneyline calibration on our own data (tests #96 locally, follows #282's ML flag).
# Closing ML no-vig p (multiplicative) vs win rate, 2024-26 vs 2027-to-date, fav p 0.75-0.99, and vs the closing spread (Normal sd 11.55 Nov-Dec / 11.0 later).
# read-only, exploratory.
import numpy as np, pandas as pd, math
from statistics import NormalDist
N=NormalDist()
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['game_id']=g.game_id.astype(str)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_ml','away_ml']).sort_values('priority').drop_duplicates('game_id'); cl['game_id']=cl.game_id.astype(str)
d=g.merge(cl[['game_id','home_ml','away_ml','home_spread']],on='game_id')
imp=lambda o: np.where(o<0,-o/(-o+100),100/(o+100))
ph,pa=imp(d.home_ml),imp(d.away_ml); d['ph']=ph/(ph+pa); d['ovr']=ph+pa
def powk(a,b):
    lo,hi=1.0,3.0
    for _ in range(50):
        k=(lo+hi)/2
        if a**k+b**k>1: lo=k
        else: hi=k
    return a**((lo+hi)/2)
d['ph_pow']=[powk(a,b) for a,b in zip(ph,pa)]
d['hw']=(d.home_score>d.away_score).astype(float)
d['fav_home']=d.ph>=0.5; d['pf']=np.where(d.fav_home,d.ph,1-d.ph); d['pp']=np.where(d.fav_home,d.ph_pow,1-d.ph_pow); d['fw']=np.where(d.fav_home,d.hw,1-d.hw)
m=pd.to_datetime(d.start_utc,utc=True).dt.tz_convert('America/New_York').dt.month
sd=np.where(m.isin([11,12]),11.55,11.0)
fs=np.where(d.fav_home,-d.home_spread,d.home_spread)  # favorite's expected margin
d['ps']=[N.cdf(x/s) if x==x else np.nan for x,s in zip(fs,sd)]
d['nd']=m.isin([11,12])
P('games with closing ML:',len(d),'seasons',d.season.value_counts().sort_index().to_dict(),'median overround',round(float(d.ovr.median()),4))
for lbl,M in [('2024-26 all',d[d.season.isin([2024,2025,2026])]),('2024-26 Nov-Dec',d[d.season.isin([2024,2025,2026])&d.nd]),('2027 to date',d[d.season==2027])]:
    P(f'== {lbl}')
    for lo,hi in [(0.75,0.85),(0.85,0.92),(0.92,0.96),(0.96,0.995)]:
        t=M[(M.pf>=lo)&(M.pf<hi)]
        if len(t)<30: continue
        se=math.sqrt(t.fw.mean()*(1-t.fw.mean())/len(t))
        u=t.dropna(subset=['ps'])
        P(f'  fav no-vig p {lo:.2f}-{hi:.2f}: n={len(t):5d} win {100*t.fw.mean():5.1f} p {100*t.pf.mean():5.1f} win-p {100*(t.fw-t.pf).mean():+5.1f} (se {100*se:.1f}) | power p {100*t.pp.mean():5.1f} win-pp {100*(t.fw-t.pp).mean():+5.1f} | spread-implied p {100*u.ps.mean():5.1f} win-ps {100*(u.fw-u.ps).mean():+5.1f}')
open('research/web_scout/scout284_cbb_fav_ml_calibration.out.txt','w').write('\n'.join(out)+'\n')
