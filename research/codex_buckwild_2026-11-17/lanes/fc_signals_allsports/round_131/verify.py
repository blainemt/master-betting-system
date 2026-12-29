#!/usr/bin/env python3
"""Independently recompute metrics and sampled features from allowed source slice."""
import csv,json,math,random
from datetime import date,timedelta
from collections import defaultdict,Counter
from pathlib import Path
P=Path(__file__).resolve().parent
with (P/'source_slice.csv').open(newline='') as f:
 groups=defaultdict(list)
 for r in csv.DictReader(f):
  yr=int(r['season']); day=date.fromisoformat(r['game_date'])
  if 2021<=yr<=2025 and date(yr,10,1)<=day<=date(yr+1,6,30): groups[r['gid']].append(r)
valid=[]
for gid,rs in groups.items():
 try:
  assert gid and len(rs)==2
  s={r['side']:r for r in rs};assert set(s)=={'home','away'}
  h,a=s['home'],s['away'];assert h['season']==a['season'] and h['game_date']==a['game_date'] and h['team'] and a['team'] and h['team']!=a['team']
  for r in (h,a):
   g,shot,att=(int(r[x]) for x in ('goals','sog','attempts'));assert 0<=g<=shot<=att
  valid.append((date.fromisoformat(h['game_date']),gid,h,a))
 except (AssertionError,ValueError,KeyError):pass
freq=Counter((g[2]['season'],g[0],t['team']) for g in valid for t in g[2:])
valid=sorted((g for g in valid if all(freq[(g[2]['season'],g[0],t['team'])]==1 for t in g[2:])),key=lambda z:(z[0],z[1]))
with (P/'scored.csv').open(newline='') as f: rows=list(csv.DictReader(f))
res=json.loads((P/'results.json').read_text())
err=0.;n=0
for split in ('2024','2025'):
 sub=[r for r in rows if r['season']==split]
 for model in ('base','higher','lower'):
  y=[int(r['y']) for r in sub]; prob=[float(r[model]) for r in sub]
  vals={'mean':sum(prob)/len(prob),'calibration':sum(p-z for p,z in zip(prob,y))/len(y),'logloss':sum(-z*math.log(p)-(1-z)*math.log1p(-p) for p,z in zip(prob,y))/len(y),'brier':sum((p-z)**2 for p,z in zip(prob,y))/len(y)}
  for key,val in vals.items():err=max(err,abs(val-res['validation'][split][model][key]));n+=1
rng=random.Random(131131)
for year in ('2024','2025'):
 for r in rng.sample([z for z in rows if z['season']==year],20):
  current=next(g for g in valid if g[1]==r['gid']); day,gid,h,a=current
  past=[g for g in valid if g[0]<=day-timedelta(days=2)]
  league=past[-200:]; away=[g for g in past if g[2]['season']==year and g[3]['team']==a['team']][-20:]; home=[g for g in past if g[2]['season']==year and g[2]['team']==h['team']][-20:]
  L=sum(int(g[3]['goals']) for g in league)/len(league); ref=sum(int(g[3]['sog']) for g in league)/len(league)
  clip=lambda x,lo,hi:max(lo,min(hi,x))
  av=clip((sum(int(g[3]['sog']) for g in away)/len(away)-ref)/10,-1,1);dv=clip((sum(int(g[3]['sog']) for g in home)/len(home)-ref)/10,-1,1); x=av*dv
  A=(sum(int(g[3]['goals']) for g in away)+10*L)/(len(away)+10);D=(sum(int(g[3]['goals']) for g in home)+10*L)/(len(home)+10);mu=clip(A*D/L+.15*av+.15*dv,.5,7)
  def prob(z):return clip(1-math.exp(-z)*(1+z+z*z/2),.005,.995)
  checks={'s':x,'base':prob(mu),'higher':prob(clip(mu+.15*x,.5,7)),'lower':prob(clip(mu-.15*x,.5,7)),'y':int(int(a['goals'])>=3)}
  for k,v in checks.items():err=max(err,abs(v-float(r[k])));n+=1
out={'metric_and_sample_checks':n,'sampled_games':40,'max_absolute_error':err,'passed':err<1e-10,'limits':'Not an independent audit of all exclusions, source vintage, custody, settlement, execution, bootstrap or multiplicity.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
assert out['passed']
