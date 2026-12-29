#!/usr/bin/env python3
"""Date-batched extra-period and travel compression replay; no network or protected pools."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib,json,subprocess,math
import numpy as np,pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
P=Path(__file__).resolve().parent;R=P.parents[2]
assert subprocess.check_output(['git','show','966585868:research/codex_buckwild_2026-11-17/lanes/nba_human/round_135/PREREG.md'])==(P/'PREREG.md').read_bytes()
# Arena cities; Manhattan/Brooklyn and Los Angeles share approximate coordinates.
C={'ATL':(33.75,-84.39,'America/New_York'),'BKN':(40.68,-73.98,'America/New_York'),'BOS':(42.37,-71.06,'America/New_York'),'CHA':(35.23,-80.84,'America/New_York'),'CHI':(41.88,-87.67,'America/Chicago'),'CLE':(41.50,-81.69,'America/New_York'),'DAL':(32.79,-96.81,'America/Chicago'),'DEN':(39.75,-105.01,'America/Denver'),'DET':(42.34,-83.06,'America/New_York'),'GSW':(37.77,-122.39,'America/Los_Angeles'),'HOU':(29.75,-95.36,'America/Chicago'),'IND':(39.76,-86.16,'America/Indiana/Indianapolis'),'LAC':(34.04,-118.27,'America/Los_Angeles'),'LAL':(34.04,-118.27,'America/Los_Angeles'),'MEM':(35.14,-90.05,'America/Chicago'),'MIA':(25.78,-80.19,'America/New_York'),'MIL':(43.05,-87.92,'America/Chicago'),'MIN':(44.98,-93.28,'America/Chicago'),'NOP':(29.95,-90.08,'America/Chicago'),'NYK':(40.75,-73.99,'America/New_York'),'OKC':(35.46,-97.52,'America/Chicago'),'ORL':(28.54,-81.38,'America/New_York'),'PHI':(39.90,-75.17,'America/New_York'),'PHX':(33.45,-112.07,'America/Phoenix'),'POR':(45.53,-122.67,'America/Los_Angeles'),'SAC':(38.58,-121.50,'America/Los_Angeles'),'SAN':(29.43,-98.44,'America/Chicago'),'TOR':(43.64,-79.38,'America/Toronto'),'UTA':(40.77,-111.90,'America/Denver'),'WAS':(38.90,-77.02,'America/New_York')}
def distance(a,b):
 lat1,lon1,_=C[a];lat2,lon2,_=C[b];q1,q2=map(math.radians,(lat1,lat2));dq=q2-q1;dl=math.radians(lon2-lon1);z=math.sin(dq/2)**2+math.cos(q1)*math.cos(q2)*math.sin(dl/2)**2
 return 12742*math.asin(math.sqrt(min(1,z)))
def zone(a,b,day):
 t=datetime(day.year,day.month,day.day,12);return (t.replace(tzinfo=ZoneInfo(C[b][2])).utcoffset()-t.replace(tzinfo=ZoneInfo(C[a][2])).utcoffset()).total_seconds()/3600
seasons=['2022-23','2023-24','2024-25','2025-26'];sources=[R/'lanes/nba_sims/round_50'/f'game_logs_{s}.parquet' for s in seasons];manifest={v['season']:v['sha256'] for v in json.loads((R/'lanes/nba_sims/round_50/sources.json').read_text())}; counts=Counter();rows=[];hashes={}
for season,path in zip(seasons,sources):
 hashes[season]=hashlib.sha256(path.read_bytes()).hexdigest();assert hashes[season]==manifest[season]
 d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','minutes','pts']);d['date']=pd.to_datetime(d.game_date).dt.normalize();d.game_id=d.game_id.astype(str);d.player_id=d.player_id.astype(str)
 assert d.season.eq(season).all() and d.date.between(f'{season[:4]}-10-01',f'{int(season[:4])+1}-06-30').all()
 invalid=d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['date','player_id'],keep=False)|d[['team','opponent','home','minutes','pts','date']].isna().any(axis=1)|(d.minutes<=0)|(d.minutes>63)|(d.pts<0)
 bad=set(d.loc[invalid,'game_id']);counts['bad_rows']+=int(invalid.sum());games=[]
 for gid,g in d.groupby('game_id',sort=False):
  counts['source_games']+=1;ok=gid not in bad and g.date.nunique()==1 and g.team.nunique()==2 and bool(__import__('re').fullmatch(r'002\d{7}',gid));sides=[]
  for team,q in g.groupby('team'):
   if len(q)<5 or q.home.nunique()!=1 or q.opponent.nunique()!=1 or not 220<=q.minutes.sum()<=320 or team not in C:ok=False
   sides.append(dict(team=team,opp=q.opponent.iloc[0],home=bool(q.home.iloc[0]),pts=float(q.pts.sum()),minutes=float(q.minutes.sum())))
  if len(sides)!=2:ok=False
  elif sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts']:ok=False
  if not ok:counts['bad_games']+=1;continue
  h=next(x for x in sides if x['home']);a=next(x for x in sides if not x['home']);games.append(dict(gid=gid,date=g.date.iloc[0],home=h['team'],away=a['team'],margin=h['pts']-a['pts'],home_minutes=h['minutes'],away_minutes=a['minutes']))
 hist=defaultdict(list);bydate=defaultdict(list)
 for g in games:bydate[g['date']].append(g)
 for day in sorted(bydate):
  batch=bydate[day];tc=Counter(t for g in batch for t in (g['home'],g['away']));valid=[g for g in batch if tc[g['home']]==tc[g['away']]==1];counts['duplicate_team_date_games']+=len(batch)-len(valid)
  for g in valid:
   hh=hist[g['home']][-10:];aa=hist[g['away']][-10:]
   if min(len(hh),len(aa))<10:counts['history_short']+=1;continue
   def f(h):
    days=(day-h[-1]['date']).days
    if days<1 or days>7:return None
    b=int(days==1); travel=distance(h[-1]['venue'],g['home'])/1000; shift=zone(h[-1]['venue'],g['home'],day); streak=0
    for v in reversed(h):
     if not v['away']:break
     streak+=1
    return np.mean([v['margin'] for v in h]),b,travel,shift,min(streak,6)
   x,z=f(hh),f(aa)
   if x is None or z is None:counts['history_stale']+=1;continue
   rows.append(dict(gid=g['gid'],date=day,season=season,home=g['home'],away=g['away'],homewin=int(g['margin']>0),hm=x[0]/20,am=z[0]/20,hb=x[1],ab=z[1],hd=x[2],ad=z[2],hz=x[3],az=z[3],hs=x[4],as_=z[4],he=x[1]*max(x[3],0),ae=z[1]*max(z[3],0),hw=x[1]*max(-x[3],0),aw=z[1]*max(-z[3],0),hr=x[1]*x[4],ar=z[1]*z[4]))
  for g in valid:
   for team,margin,minutes in [(g['home'],g['margin'],g['home_minutes']),(g['away'],-g['margin'],g['away_minutes'])]:hist[team].append(dict(date=day,venue=g['home'],margin=margin,minutes=minutes,away=(team==g['away'])))
d=pd.DataFrame(rows);assert not d.gid.duplicated().any()
d.to_csv(P/'features.csv.gz',index=False,compression={'method':'gzip','mtime':0})
y=d.homewin.to_numpy();tr=d.season.isin(seasons[:2]).to_numpy(); val=d.season.isin(seasons[2:]).to_numpy()
base=['hm','am','hb','ab','hd','ad','hz','az','hs','as_']; x=d[base].to_numpy(float);mu=x[tr].mean(axis=0);sd=x[tr].std(axis=0);assert np.all(sd>0)
X=np.column_stack([np.ones(len(d)),(x-mu)/sd])
def fit(A):
 def obj(b):
  z=A@b;grad=A.T@(expit(z)-y[tr])/len(z);grad[1:]+=.02*b[1:];return np.mean(np.logaddexp(0,z)-y[tr]*z)+.01*np.dot(b[1:],b[1:]),grad
 r=minimize(obj,np.zeros(A.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':2000});err=float(np.max(abs(obj(r.x)[1])));assert err<1e-6;return r.x,err
def loss(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
def infer(v,group,seed):
 _,inv=np.unique(group,return_inverse=True);s=np.bincount(inv,weights=v);n=np.bincount(inv);rng=np.random.default_rng(seed);boot=[];ext=0
 for _ in range(40):
  ix=rng.integers(0,len(s),(250,len(s)));boot.extend((s[ix].sum(axis=1)/n[ix].sum(axis=1)).tolist())
 for _ in range(80):ext+=int((np.abs(rng.choice([-1,1],(250,len(s)))@s)>=abs(s.sum())-1e-12).sum())
 return [float(q) for q in np.quantile(boot,[.025,.975])],(ext+1)/20001
b0,g0=fit(X[tr]);p0=np.clip(expit(X@b0),.001,.999)
masks={s:d.season.eq(s).to_numpy() for s in seasons[2:]};masks['pooled']=val;masks['nov2025']=d.date.between('2025-11-01','2025-11-30').to_numpy()
out={'prereg_commit':'966585868','source_sha256':hashes,'source_counts':dict(counts),'training_games':int(tr.sum()),'baseline_gradient':g0,'tests':{}};pvalues=[]
for i,(name,cols) in enumerate([('east',['he','ae']),('west',['hw','aw']),('road',['hr','ar'])]):
 a=d[cols].to_numpy(float); am=a[tr].mean(axis=0);asd=a[tr].std(axis=0); assert np.all(asd>0)
 A=np.column_stack([X,(a-am)/asd]);beta,grad=fit(A[tr]);p=np.clip(expit(A@beta),.001,.999);delta=loss(y,p0)-loss(y,p);metrics={}
 for label,m in masks.items():
  metrics[label]={'n':int(m.sum()),'dates':int(d.loc[m,'date'].nunique()),'active_games':int((np.any(a[m]!=0,axis=1)).sum()),'hit':float(y[m].mean()),'baseline_mean':float(p0[m].mean()),'challenger_mean':float(p[m].mean()),'baseline_ll':float(loss(y[m],p0[m]).mean()),'challenger_ll':float(loss(y[m],p[m]).mean()),'baseline_brier':float(np.mean((y[m]-p0[m])**2)),'challenger_brier':float(np.mean((y[m]-p[m])**2)),'gain':float(delta[m].mean())}
 gc,gp=infer(delta[val],d.loc[val,'gid'].to_numpy(),135000+100*i);dc,dp=infer(delta[val],d.loc[val,'date'].astype(str).to_numpy(),135001+100*i)
 eligible=all(metrics[s]['n']>=200 and metrics[s]['dates']>=30 and metrics[s]['active_games']>=20 for s in seasons[2:]);pv=max(gp,dp) if eligible else 1.;pvalues.append(pv)
 metrics['pooled'].update(game_ci=gc,date_ci=dc,game_p=gp,date_p=dp,p=pv,eligible=eligible)
 out['tests'][name]={'metrics':metrics,'fit_gradient':grad,'interaction_columns':cols,'training_active':int((np.any(a[tr]!=0,axis=1)).sum()),'coefficients':beta.tolist()}
ps=np.array(pvalues+[1.]*6);order=np.argsort(ps);n=len(ps)
def adj(f):
 q=np.empty(n);q[order]=np.minimum(1,np.minimum.accumulate((ps[order]*n*f/np.arange(1,n+1))[::-1])[::-1]);return q.tolist()
out['multiplicity']={'predictive_tests':3,'economic_tests':0,'slots':9,'p':ps.tolist(),'BH':adj(1),'BY':adj(sum(1/i for i in range(1,n+1)))}
for i,name in enumerate(['east','west','road']):
 z=out['tests'][name];v=z['metrics'];v['pooled']['BH']=out['multiplicity']['BH'][i];v['pooled']['BY']=out['multiplicity']['BY'][i];z['development_pass']=bool(v['pooled']['eligible'] and v['2024-25']['gain']>0 and v['2025-26']['gain']>0 and v['pooled']['game_ci'][0]>0 and v['pooled']['date_ci'][0]>0 and v['pooled']['BY']<.05)
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
