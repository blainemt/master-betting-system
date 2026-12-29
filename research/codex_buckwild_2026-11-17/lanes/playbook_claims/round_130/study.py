#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import hashlib, json, subprocess, math
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq

P=Path(__file__).resolve().parent
root=P.parents[4]
# Locate repository explicitly, to avoid an implicit working-directory dependency.
root=Path('/workspace/master-betting')
reg=P/'PREREG.md'; rel=reg.relative_to(root)
commit=subprocess.check_output(['git','-C',str(root),'log','-1','--format=%H','--',str(rel)],text=True).strip()
assert subprocess.check_output(['git','-C',str(root),'show',f'{commit}:{rel}'])==reg.read_bytes()
src=P.parent/'round_96'/'selected_legs.parquet'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(src)=='347f8fbf39fb64da36a42be9c697f1a70e8d07b957c8a23849f09a6342be094b'
d=pq.read_table(src,columns=['day','league','side','family','y','ask','model_p','game','player'],filters=[('day','>=','2026-11-10'),('day','<=','2026-11-23')]).to_pandas()
d=d.loc[d.league.isin(['nhl','nba']) & d.side.eq('no') & d.family.eq('player_points') & d.y.isin([0,1]) & d.ask.ge(.65) & d.ask.lt(.90) & d.model_p.gt(0) & d.model_p.lt(1) & d.game.notna() & d.game.ne('') & d.player.notna() & d.player.ne('')].copy()
assert not d.duplicated(['league','game','player']).any()
assert d.groupby(['league','game']).day.nunique().max()==1

def measures(a):
 w,x,z,g,gx,gz=np.moveaxis(a,-1,0)
 with np.errstate(divide='ignore',invalid='ignore'):
  m=x/w; pair=z/w-m*m; game=gz/g-2*m*gx/g+m*m
  separate_game=gz/g-(gx/g)**2
 return np.stack([pair,game,pair-game,pair-separate_game,m],axis=-1)

def summarize(z):
 y=z.y.to_numpy(float); a=z.ask.to_numpy(float); p=z.model_p.to_numpy(float)
 fee=lambda v:np.ceil(100*.07*v*(1-v))/100
 c=a+fee(a); t=a+.01+fee(a+.01)
 ll=lambda v:float(np.mean(-y*np.log(v)-(1-y)*np.log1p(-v)))
 return dict(legs=len(z),games=int(z.game.nunique()),dates=int(z.day.nunique()),hit=float(y.mean()),model=float(p.mean()),ask=float(a.mean()),model_ll=ll(p),ask_ll=ll(a),model_brier=float(np.mean((p-y)**2)),ask_brier=float(np.mean((a-y)**2)),hit_minus_model=float(np.mean(y-p)),hit_minus_ask=float(np.mean(y-a)),roi=float((y-c).sum()/c.sum()),roi_stress=float((y-t).sum()/t.sum()))

rngg=np.random.default_rng(130032); rngd=np.random.default_rng(130033)
out={'prereg_commit':commit,'source_sha256':sha(src),'sports':{},'tests':[],'multiplicity':{'m':2}}
for sport in ('nba','nhl'):
 s=d[d.league.eq(sport)]; rows=[]
 for (day,game),v in s.groupby(['day','game'],sort=True):
  r=(v.y-v.ask).to_numpy(float); n=len(r); w=n*(n-1)//2
  if w:
   x=(n-1)*r.sum()/2; z=(r.sum()**2-r@r)/2
   rows.append((day,game,w,x,z,1,x/w,z/w))
 a=np.array([r[2:] for r in rows],float); days=np.array([r[0] for r in rows]); val=measures(a.sum(axis=0)); n=len(a)
 gd=a[rngg.integers(n,size=(5000,n))].sum(axis=1); gb=measures(gd)[:,2]
 dates=np.unique(days); byday=np.stack([a[days==x].sum(axis=0) for x in dates]); dd=byday[rngd.integers(len(dates),size=(5000,len(dates)))].sum(axis=1); db=measures(dd)[:,2]
 good=np.isfinite(gb); goodd=np.isfinite(db); eligible=n>=20 and len(dates)>=5 and good.sum()>=4500 and goodd.sum()>=4500
 p=float((1+np.count_nonzero(np.abs(gb[good]-val[2])>=abs(val[2])))/5001) if eligible else 1.
 pairs=a[:,0]; k=math.ceil(n*.1); top=float(np.sort(pairs)[-k:].sum()/pairs.sum())
 # Identity works for the unresampled data; compare against explicit per-game centered moments.
 m=val[4]; zz=a[:,5]-2*m*a[:,4]+m*m
 cov=float(np.mean((pairs-pairs.mean())*(zz-zz.mean()))/pairs.mean())
 assert np.isclose(cov,val[2],rtol=1e-10,atol=1e-12)
 out['sports'][sport]={**summarize(s),'pair_games':n,'pair_dates':int(len(dates)),'pairs':int(pairs.sum()),'top_game_count':k,'top_pair_share':top,'pair_moment':float(val[0]),'game_moment':float(val[1]),'difference':float(val[2]),'r122_difference':float(val[3]),'center':float(m),'identity':cov}
 out['tests'].append({'sport':sport,'estimate':float(val[2]),'game_ci':np.quantile(gb[good],[.025,.975]).tolist() if eligible else None,'date_ci':np.quantile(db[goodd],[.025,.975]).tolist() if eligible else None,'p':p,'finite_game':int(good.sum()),'finite_date':int(goodd.sum()),'eligible':bool(eligible)})
ps=np.array([x['p'] for x in out['tests']]); order=np.argsort(ps)
for name,f in [('BH',1),('BY',1.5)]:
 q=np.empty(2); q[order]=np.minimum(1,np.minimum.accumulate((ps[order]*2*f/np.arange(1,3))[::-1])[::-1]);out['multiplicity'][name]=q.tolist()
out['cross_sport']={k:out['sports']['nhl'][k]-out['sports']['nba'][k] for k in ('pair_moment','game_moment','r122_difference')}
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
