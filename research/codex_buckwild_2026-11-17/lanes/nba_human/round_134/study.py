#!/usr/bin/env python3
"""R134: deliberately floor later-season recorded clocks; no sealed data."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
from pathlib import Path
from collections import Counter
import hashlib,json,subprocess
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
ROOT=P.parents[4]
reg=P/'PREREG.md';rel=reg.relative_to(ROOT)
commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(rel)],cwd=ROOT,text=True).strip()
assert subprocess.check_output(['git','show',f'{commit}:{rel}'],cwd=ROOT)==reg.read_bytes()
src=P.parents[1]/'nba_sims'/'round_50'
manifest={x['season']:x['sha256'] for x in json.loads((src/'sources.json').read_text())}
rows=[];audit={}; hashes={}
for yr in (2024,2025):
 season=f'{yr}-{str(yr+1)[-2:]}'
 path=src/f'game_logs_{season}.parquet'; digest=hashlib.sha256(path.read_bytes()).hexdigest();assert digest==manifest[season];hashes[season]=digest
 d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','pts','minutes'])
 d['game_id']=d.game_id.astype('string');d['player_id']=d.player_id.astype('string')
 d['team']=d.team.replace({'SAN':'SAS'});d['opponent']=d.opponent.replace({'SAN':'SAS'})
 d['date']=pd.to_datetime(d.game_date,errors='coerce').dt.normalize()
 d['minutes']=pd.to_numeric(d.minutes,errors='coerce');d['pts']=pd.to_numeric(d.pts,errors='coerce')
 d=d[d.game_id.str.fullmatch(r'002\d{7}',na=False)&d.date.between(f'{yr}-10-01',f'{yr+1}-06-30')].copy()
 # Placeable games enter rest history before validity filtering.
 a=d[['game_id','date','team']].dropna().drop_duplicates().sort_values(['team','date','game_id'])
 a['amb']=a.groupby(['team','date']).game_id.transform('nunique').ne(1)
 a['prev']=a.groupby('team').date.shift();a['prevamb']=a.groupby('team').amb.shift().fillna(True).astype(bool)
 a['rest']=(a.date-a.prev).dt.days;a.loc[a.amb|a.prevamb,'rest']=np.nan
 rests={(r.game_id,r.team):r.rest for r in a.itertuples()}
 mins=d.minutes.to_numpy(); finite=np.isfinite(mins)
 safe=np.where(finite,mins,0);floors=np.floor(safe);secs=np.rint((safe-floors)*100)
 d['clock']=floors*60+secs
 badrow=(d[['game_id','date','season','player_id','team','opponent','home','pts','minutes']].isna().any(axis=1)|~d.season.eq(season)|~d.home.isin([0,1,True,False])|~np.isfinite(d.pts.to_numpy())|~finite|d.minutes.le(0)|d.minutes.gt(63)|pd.Series(secs>=60,index=d.index)|d.pts.lt(0)|d.duplicated(['game_id','player_id'],keep=False))
 bad=set(d.loc[badrow,'game_id']);c=Counter(raw_rows=len(d),raw_games=d.game_id.nunique(),bad_row_games=len(bad))
 for gid,g in d.groupby('game_id',sort=False):
  if gid in bad or g.date.nunique()!=1 or g.team.nunique()!=2:
   c['excluded_game']+=1;continue
  sides=[]
  for team,t in g.groupby('team'):
   if len(t)<6 or t.home.nunique()!=1 or t.opponent.nunique()!=1 or not 30<=t.pts.sum()<=200:break
   sec=t.clock.to_numpy();total=float(sec.sum()); ot=int(round((total-14400)/1500)); expected=14400+1500*ot
   if ot<0 or abs(total-expected)>60:break
   exact=np.sort(sec)[::-1]; fl=np.sort(np.floor(sec/60))[::-1]; denom=fl.sum()
   if denom<=0:break
   exactshare=float(exact[:5].sum()/total); floorshare=float(fl[:5].sum()/denom)
   err=100*(floorshare-exactshare)
   sides.append(dict(team=team,opp=t.opponent.iloc[0],home=bool(t.home.iloc[0]),pts=float(t.pts.sum()),ot=ot,error=err,abserr=abs(err),gap=float(fl[4]-fl[5]),rest=rests.get((gid,team),np.nan)))
  if len(sides)!=2 or sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts'] or sides[0]['ot']!=sides[1]['ot']:
   c['excluded_game']+=1;continue
  c['valid_games']+=1
  for x,y in ((sides[0],sides[1]),(sides[1],sides[0])):
   rows.append(dict(season=season,date=g.date.iloc[0].strftime('%Y-%m-%d'),gid=str(gid),team=x['team'],error=x['error'],abserr=x['abserr'],gap=x['gap'],margin=abs(x['pts']-y['pts']),rest=x['rest']))
 audit[season]=dict(c)
d=pd.DataFrame(rows);d.to_csv(P/'clock_slice.csv.gz',index=False,compression={'method':'gzip','mtime':0})
def masks(x,kind):
 if kind=='margin':return x.margin.ge(20),x.margin.le(5)
 if kind=='rest':return x.rest.eq(1),x.rest.ge(3)
 return x.gap.eq(0),x.gap.ge(3)
def analysis(frame,kind,seed,infer=False):
 a,b=masks(frame,kind);select=a|b;x=frame[select].copy();x['group']=np.where(a[select],1,0)
 x1=x[x.group.eq(1)];x0=x[x.group.eq(0)]
 result=dict(n_group1=len(x1),n_group0=len(x0),games_group1=x1.gid.nunique(),games_group0=x0.gid.nunique(),dates_group1=x1.date.nunique(),dates_group0=x0.date.nunique())
 if not len(x1) or not len(x0):return result
 m1=float(x1.abserr.mean());m0=float(x0.abserr.mean());delta=m1-m0
 result.update(mean_abs1=m1,mean_abs0=m0,signed1=float(x1.error.mean()),signed0=float(x0.error.mean()),difference=delta)
 if not infer:return result
 if min(result['games_group1'],result['games_group0'])<30:result.update(eligible=False,p=1.0);return result
 y=x.abserr.to_numpy();g=x.group.to_numpy();n1=g.sum();n0=len(g)-n1
 def cluster(col,seed):
  inv=pd.factorize(x[col],sort=True)[0];nc=int(inv.max()+1)
  c1=np.bincount(inv,weights=g,minlength=nc);c0=np.bincount(inv,weights=1-g,minlength=nc)
  s1=np.bincount(inv,weights=y*g,minlength=nc);s0=np.bincount(inv,weights=y*(1-g),minlength=nc)
  infl=(s1-m1*c1)/n1-(s0-m0*c0)/n0
  rng=np.random.default_rng(seed);boot=[];extreme=0
  for _ in range(50):
   ix=rng.integers(0,nc,size=(200,nc));den1=c1[ix].sum(axis=1);den0=c0[ix].sum(axis=1)
   assert np.all(den1>0) and np.all(den0>0)
   boot.extend((s1[ix].sum(axis=1)/den1-s0[ix].sum(axis=1)/den0).tolist())
   signs=rng.choice([-1,1],size=(200,nc));extreme+=int(np.count_nonzero(np.abs(signs@infl)>=abs(delta)))
  return list(map(float,np.quantile(boot,[.025,.975]))),(extreme+1)/10001
 ci,gp=cluster('gid',seed);di,dp=cluster('date',seed+1)
 result.update(eligible=True,game_ci=ci,date_ci=di,game_p=gp,date_p=dp,p=max(gp,dp));return result
out=dict(prereg_commit=commit,hashes=hashes,audit=audit,scope='Synthetic floor of recorded later-season minute:second values; source is not authenticated full official roster.',comparisons={})
for i,k in enumerate(('margin','rest','gap')):
 out['comparisons'][k]=dict(discovery=analysis(d[d.season.eq('2024-25')],k,13400+10*i),validation=analysis(d[d.season.eq('2025-26')],k,13400+10*i,True),nov2025=analysis(d[d.date.between('2025-11-01','2025-11-30')],k,13400+10*i))
p=np.array([out['comparisons'][k]['validation'].get('p',1) for k in ('margin','rest','gap')]+[1.,1.,1.]);order=np.argsort(p);n=len(p)
def adjust(factor):
 q=np.empty(n);q[order]=np.minimum(1,np.minimum.accumulate((p[order]*n*factor/np.arange(1,n+1))[::-1])[::-1]);return list(map(float,q))
out['multiplicity']=dict(planned_comparisons=3,run_comparisons=sum(bool(out['comparisons'][k]['validation'].get('eligible')) for k in ('margin','rest','gap')),economic_comparisons=0,slots=6,p=p.tolist(),BH=adjust(1),BY=adjust(sum(1/i for i in range(1,n+1))))
for i,k in enumerate(('margin','rest','gap')):
 z=out['comparisons'][k]['validation'];dis=out['comparisons'][k]['discovery'];z['BH']=out['multiplicity']['BH'][i];z['BY']=out['multiplicity']['BY'][i]
 same=(z.get('game_ci',[0,0])[0]>0 and z.get('date_ci',[0,0])[0]>0 and dis.get('difference',0)>0) or (z.get('game_ci',[0,0])[1]<0 and z.get('date_ci',[0,0])[1]<0 and dis.get('difference',0)<0)
 z['local_pass']=bool(z.get('eligible') and z['BY']<.05 and same)
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
