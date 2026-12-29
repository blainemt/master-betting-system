#!/usr/bin/env python3
"""R133 fixed conditional clock-bound audit; no current-season or quote data."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[key]='1'
from pathlib import Path
from collections import Counter, defaultdict
import hashlib,json,subprocess
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
ROOT=P.parents[4]
rel=(P/'PREREG.md').relative_to(ROOT)
commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(rel)],cwd=ROOT,text=True).strip()
assert subprocess.check_output(['git','show',f'{commit}:{rel}'],cwd=ROOT)==(P/'PREREG.md').read_bytes()
src=P.parents[1]/'nba_sims/round_50'
manifest={x['season']:x['sha256'] for x in json.loads((src/'sources.json').read_text())}
rows=[]; audit={}; hashes={}
for yr in (2022,2023):
 season=f'{yr}-{str(yr+1)[-2:]}'
 path=src/f'game_logs_{season}.parquet'
 digest=hashlib.sha256(path.read_bytes()).hexdigest(); assert digest==manifest[season]; hashes[season]=digest
 d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','pts','minutes'])
 d['game_id']=d.game_id.astype('string');d['player_id']=d.player_id.astype('string')
 d['team']=d.team.replace({'SAN':'SAS'});d['opponent']=d.opponent.replace({'SAN':'SAS'})
 d['date']=pd.to_datetime(d.game_date,errors='coerce').dt.normalize()
 d['minutes']=pd.to_numeric(d.minutes,errors='coerce');d['pts']=pd.to_numeric(d.pts,errors='coerce')
 game_id_ok=d.game_id.str.fullmatch(r'002\d{7}',na=False)
 d=d[game_id_ok & d.date.between(f'{yr}-10-01',f'{yr+1}-06-30')].copy()
 # Histories include all placeable observed games, even those subsequently rejected.
 appearances=d[['game_id','date','team']].dropna().drop_duplicates()
 appearances=appearances.sort_values(['team','date','game_id'])
 date_count=appearances.groupby(['team','date']).game_id.transform('nunique')
 appearances['ambiguous']=date_count.ne(1)
 appearances['previous']=appearances.groupby('team').date.shift()
 appearances['previous2']=appearances.groupby('team').date.shift(2)
 appearances['prev2_ambiguous']=appearances.groupby('team').ambiguous.shift(2).fillna(True).astype(bool)
 appearances['prev_ambiguous']=appearances.groupby('team').ambiguous.shift().fillna(True).astype(bool)
 appearances['rest']=(appearances.date-appearances.previous).dt.days
 appearances.loc[appearances.ambiguous|appearances.prev_ambiguous,'rest']=np.nan
 appearances['three_in_three']=(appearances.rest.eq(1) & ((appearances.date-appearances.previous2).dt.days==2) & ~appearances.prev2_ambiguous)
 rest={(r.game_id,r.team):(r.rest,r.three_in_three) for r in appearances.itertuples()}
 badrow=(d[['game_id','date','season','player_id','team','opponent','home','pts','minutes']].isna().any(axis=1)|~d.season.eq(season)|~d.home.isin([0,1,True,False])|d.minutes.le(0)|d.minutes.gt(63)|(d.minutes!=np.floor(d.minutes))|d.pts.lt(0)|d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['game_id','team','player_id'],keep=False))
 bad=set(d.loc[badrow,'game_id']);count=Counter(raw_rows=len(d),raw_games=d.game_id.nunique(),bad_row_games=len(bad))
 for gid,g in d.groupby('game_id',sort=False):
  if gid in bad or g.date.nunique()!=1 or g.team.nunique()!=2:
   count['excluded_game']+=1;continue
  sides=[]
  for team,t in g.groupby('team'):
   if len(t)<6 or t.home.nunique()!=1 or t.opponent.nunique()!=1 or not 225<=t.minutes.sum()<=270 or not 30<=t.pts.sum()<=200:
    break
   m=np.sort(t.minutes.to_numpy())[::-1]; total=float(m.sum()); top=float(m[:5].sum()); n=len(m); sec=59/60
   lo=top/(total+(n-5)*sec); hi=(top+5*sec)/(total+5*sec)
   assert lo<=top/total<=hi
   sides.append(dict(team=team,opp=t.opponent.iloc[0],home=bool(t.home.iloc[0]),pts=float(t.pts.sum()),width=100*(hi-lo),gap=float(m[4]-m[5]),rest=rest.get((gid,team),(np.nan,False))[0],three_in_three=rest.get((gid,team),(np.nan,False))[1]))
  if len(sides)!=2 or sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts']:
   count['excluded_game']+=1;continue
  count['valid_games']+=1
  for a,b in ((sides[0],sides[1]),(sides[1],sides[0])):
   rows.append(dict(season=season,date=g.date.iloc[0].strftime('%Y-%m-%d'),gid=str(gid),team=a['team'],width=a['width'],gap=a['gap'],margin=abs(a['pts']-b['pts']),rest=a['rest'],three_in_three=a['three_in_three']))
 audit[season]=dict(count)
d=pd.DataFrame(rows)
d.to_csv(P/'clock_slice.csv.gz',index=False,compression={'method':'gzip','mtime':0})

def getgroups(frame,kind):
 if kind=='margin': return frame.margin.ge(20),frame.margin.le(5)
 if kind=='rest': return frame.three_in_three,frame.rest.ge(3)
 return frame.gap.eq(0),frame.gap.ge(3)

def analysis(frame,kind,seed, inference=False):
 a,b=getgroups(frame,kind); x=frame[a|b].copy(); x['group']=np.where(a[a|b],1,0)
 n1=int(x.group.sum());n0=int(len(x)-n1)
 result={'n_group1':n1,'n_group0':n0,'games_group1':int(x[x.group.eq(1)].gid.nunique()),'games_group0':int(x[x.group.eq(0)].gid.nunique()),'dates':int(x.date.nunique())}
 if not n1 or not n0:return result
 y=x.width.to_numpy();g=x.group.to_numpy(); mean1=float(y[g==1].mean());mean0=float(y[g==0].mean());delta=mean1-mean0
 result.update(mean1=mean1,mean0=mean0,difference=delta)
 if not inference:return result
 if min(result['games_group1'],result['games_group0'])<50:
  result.update(eligible=False,p=1.0);return result
 def cluster(col,seed):
  inv=pd.factorize(x[col],sort=True)[0]; nc=int(inv.max()+1)
  c1=np.bincount(inv,weights=g,minlength=nc); c0=np.bincount(inv,weights=1-g,minlength=nc)
  s1=np.bincount(inv,weights=y*g,minlength=nc); s0=np.bincount(inv,weights=y*(1-g),minlength=nc)
  influence=(s1-mean1*c1)/n1-(s0-mean0*c0)/n0
  rng=np.random.default_rng(seed);draw=[];exceed=0
  for i in range(50):
   ix=rng.integers(0,nc,size=(200,nc));v1=c1[ix].sum(axis=1);v0=c0[ix].sum(axis=1)
   assert np.all(v1>0) and np.all(v0>0)
   draw.extend((s1[ix].sum(axis=1)/v1-s0[ix].sum(axis=1)/v0).tolist())
   signs=rng.choice([-1,1],size=(200,nc));exceed+=int(np.count_nonzero(np.abs(signs@influence)>=abs(delta)))
  return [float(t) for t in np.quantile(draw,[.025,.975])],(exceed+1)/10001
 ci,gp=cluster('gid',seed);di,dp=cluster('date',seed+1)
 result.update(eligible=True,game_ci=ci,date_ci=di,game_p=gp,date_p=dp,p=max(gp,dp))
 return result
out={'prereg_commit':commit,'hashes':hashes,'audit':audit,'scope':'Conditional listed-player bounds, not actual full-roster error','comparisons':{}}
for i,kind in enumerate(('margin','rest','gap')):
 out['comparisons'][kind]={'discovery':analysis(d[d.season.eq('2022-23')],kind,133000+i*10), 'validation':analysis(d[d.season.eq('2023-24')],kind,133000+i*10,True), 'nov2023':analysis(d[d.date.between('2023-11-01','2023-11-30')],kind,133000+i*10)}
p=np.array([out['comparisons'][k]['validation'].get('p',1) for k in ('margin','rest','gap')]+[1.,1.,1.]);order=np.argsort(p);n=len(p)
def adjust(factor):
 q=np.empty(n);q[order]=np.minimum(1,np.minimum.accumulate((p[order]*n*factor/np.arange(1,n+1))[::-1])[::-1]);return [float(t) for t in q]
out['multiplicity']={'planned_measurement_tests':3,'run_measurement_tests':sum(bool(out['comparisons'][k]['validation'].get('eligible')) for k in ('margin','rest','gap')),'economic_tests':0,'slots':6,'p':p.tolist(),'BH':adjust(1),'BY':adjust(sum(1/i for i in range(1,n+1)))}
for i,k in enumerate(('margin','rest','gap')):
 x=out['comparisons'][k]['validation'];x['BH']=out['multiplicity']['BH'][i];x['BY']=out['multiplicity']['BY'][i]
 x['local_pass']=bool(x.get('eligible') and x['BY']<.05 and ((x['game_ci'][0]>0 and x['date_ci'][0]>0) or (x['game_ci'][1]<0 and x['date_ci'][1]<0)))
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
