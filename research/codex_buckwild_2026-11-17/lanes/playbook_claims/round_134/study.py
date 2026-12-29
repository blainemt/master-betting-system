#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import hashlib, json, subprocess
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE=Path(__file__).resolve().parent
ROOT=Path('/workspace/master-betting')
SRC=HERE.parent/'round_96/selected_legs.parquet'
prereg=str((HERE/'PREREG.md').relative_to(ROOT))
commit=subprocess.check_output(['git','log','-1','--format=%H','--',prereg],cwd=ROOT,text=True).strip()
assert subprocess.check_output(['git','show',f'{commit}:{prereg}'],cwd=ROOT)==(HERE/'PREREG.md').read_bytes()
h=hashlib.sha256(SRC.read_bytes()).hexdigest()
cols=['day','ticker','side','league','family','ask','model_p','player','game','y']
df=pq.read_table(SRC,columns=cols,filters=[('day','<=','2026-11-23')]).to_pandas()
for c in ('ask','model_p','y'): df[c]=pd.to_numeric(df[c],errors='coerce')
mask=(df.league.isin(['nba','nhl']) & df.side.eq('no') & df.family.fillna('').str.startswith('player_') & (df.league.ne('nhl') | df.family.eq('player_points')) & df.y.isin([0,1]) & df.ask.ge(.75) & df.ask.lt(1) & df.model_p.gt(0) & df.model_p.lt(1) & df.player.notna() & df.player.ne('') & df.game.notna() & df.game.ne('') & df.day.notna())
df=df.loc[mask].copy()
assert not df.duplicated(['league','game','player']).any()
assert df.groupby(['league','game']).day.nunique().max()<=1
assert df.day.le('2026-11-23').all()
records=[]
for (sport,day,game),g in df.groupby(['league','day','game'],sort=True):
 g=g.sort_values(['player','ticker']); n=len(g); i,j=np.triu_indices(n,1)
 y=g.y.to_numpy(float); a=g.ask.to_numpy(float); m=g.model_p.to_numpy(float)
 if len(i): records.append({'sport':sport,'day':day,'game':game,'legs':n,'pairs':len(i),'joint':float(np.sum(y[i]*y[j])),'ask':float(np.sum(a[i]*a[j])),'model':float(np.sum(m[i]*m[j]))})
games=pd.DataFrame(records)
res={'prereg_commit':commit,'source_sha256':h,'source':'round_96/selected_legs.parquet','split':'exposed through 2026-11-23','family_m':4,'endpoints':[]}
rngg=np.random.default_rng(134032); rngd=np.random.default_rng(134033)
for sport in ('nhl','nba'):
 g=games[games.sport.eq(sport)].copy().reset_index(drop=True); n=len(g); d=g.day.nunique()
 sportdf=df[df.league.eq(sport) & df.game.isin(g.game)]
 eligible=n>=20 and d>=5
 for baseline in ('ask','model'):
  total=g.pairs.sum(); point=float((g.joint.sum()-g[baseline].sum())/total) if total else None
  out={'sport':sport,'benchmark':baseline,'games':n,'dates':int(d),'legs_in_paired_games':int(len(sportdf)),'pairs':int(total),'joint_hit_rate':float(g.joint.sum()/total) if total else None,'mean_product':float(g[baseline].sum()/total) if total else None,'residual':point,'testable':bool(eligible),'p':1.,'game_ci95':None,'date_ci95':None}
  if eligible:
   num=(g.joint-g[baseline]).to_numpy(float); den=g.pairs.to_numpy(float)
   w=rngg.multinomial(n,np.full(n,1/n),size=5000)
   draws=(w@num)/(w@den); draws=draws[np.isfinite(draws)]
   out['game_boot_finite']=len(draws)
   if len(draws)>=4950:
    out['game_ci95']=[float(x) for x in np.quantile(draws,[.025,.975])]
    out['p']=float((1+np.sum(np.abs(draws-point)>=abs(point)))/5001)
   else: out['testable']=False
   daily=g.assign(num=num,den=den).groupby('day')[['num','den']].sum(); nd=len(daily)
   w=rngd.multinomial(nd,np.full(nd,1/nd),size=5000)
   b=(w@daily.num.to_numpy())/(w@daily.den.to_numpy()); b=b[np.isfinite(b)]
   out['date_boot_finite']=len(b)
   if len(b)>=4950: out['date_ci95']=[float(x) for x in np.quantile(b,[.025,.975])]
  res['endpoints'].append(out)
def adjust(ps,mult):
 p=np.array(ps);order=np.argsort(p);m=len(p);q=np.minimum.accumulate((p[order]*m*mult/np.arange(1,m+1))[::-1])[::-1];out=np.empty(m);out[order]=np.minimum(1,q);return out
ps=[e['p'] for e in res['endpoints']]
for e,bh,by in zip(res['endpoints'],adjust(ps,1),adjust(ps,sum(1/i for i in range(1,5)))): e.update(bh_q=float(bh),by_q=float(by))
(HERE/'results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
print(json.dumps(res,indent=2))
