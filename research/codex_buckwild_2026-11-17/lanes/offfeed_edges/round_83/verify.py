"""Independent 2025 replay of point estimates; no inference or source authentication."""
from pathlib import Path
import json, numpy as np, pandas as pd
P=Path(__file__).resolve().parent
D=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
assert D.season.between(2021,2025).all()
D=D[(D.neutral_site_verified==0)&D[['gid','team','arena','venue','game_date','sog','missed']].notna().all(axis=1)&(D.sog>=0)&(D.missed>=0)].copy();D['n']=D.sog+D.missed;D=D[D.n>0]
good=[]
for gid,g in D.groupby('gid'):
 if len(g)==2 and set(g.side)=={'home','away'} and all(g[c].nunique()==1 for c in ['arena','venue','season','game_date']) and g.team.nunique()==2:good.append(gid)
D=D[D.gid.isin(good)]; tr=D[D.season<2025];te=D[D.season==2025];aw=tr[tr.side=='away']; league=aw.sog.sum()/aw.n.sum()
bases={}
for team,g in aw.groupby('team'):
 if len(g)>=10:bases[team]=(g.sog.sum()+100*league)/(g.n.sum()+100)
modes={}
for arena,g in tr.groupby('arena'):
 by=g.groupby('venue').gid.nunique();modes[arena]=sorted(by[by==by.max()].index)[0]
prior={}
for gid,g in tr.groupby('gid'):
 if all(row.team in bases and modes.get(row.arena)==row.venue for row in g.itertuples()):
  for row in g.itertuples():
   k=(row.arena,row.side); a=prior.setdefault(k,[0.,0.,0]);a[0]+=row.sog-row.n*bases[row.team];a[1]+=row.n;a[2]+=1
arena={}
for (rink,side),v in prior.items():
 if side=='home' and v[2]>=20 and (rink,'away') in prior and prior[(rink,'away')][2]>=20:
  a=prior[(rink,'away')];arena[rink]=v[0]/(v[1]+300)-a[0]/(a[1]+300)
sums={s:[0.,0.,0.,0.,0] for s in (1,-1)};games=0
for gid,g in te.groupby('gid'):
 if not all(row.team in bases and row.arena in arena and modes.get(row.arena)==row.venue for row in g.itertuples()):continue
 games+=1
 for row in g.itertuples():
  b=np.clip(bases[row.team],.005,.995)
  for sign in (1,-1):
   p=np.clip(b+sign*.5*(1 if row.side=='home' else -1)*arena[row.arena],.005,.995);v=sums[sign]
   v[0]+=-row.sog*np.log(b)-row.missed*np.log1p(-b);v[1]+=-row.sog*np.log(p)-row.missed*np.log1p(-p);v[2]+=row.n;v[3]+=row.sog;v[4]+=1
results=json.loads((P/'results.json').read_text()); checks={}
for sign,label in [(1,'persistence'),(-1,'reversal')]:
 r=next(r for r in results['results'] if r['season']==2025 and r['direction']==label);v=sums[sign];checks[label]={'games_match':games==r['games'],'attempts_match':int(v[2])==r['attempts'],'baseline_ll_matches':abs(v[0]/v[2]-r['baseline_ll'])<1e-10,'adjusted_ll_matches':abs(v[1]/v[2]-r['adjusted_ll'])<1e-10}
checks={k:{name:bool(value) for name,value in v.items()} for k,v in checks.items()}
assert all(all(d.values()) for d in checks.values())
(P/'verification.json').write_text(json.dumps({'scope':'independent reconstruction of 2025 point estimates only; no interval, source authentication or causal audit','checks':checks},indent=2)+'\n');print(json.dumps(checks))
