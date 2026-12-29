"""Round-66 fixed, prior-only referee/player free-throw replay; completed seasons only."""
from pathlib import Path
from collections import defaultdict,deque,Counter
import json
import numpy as np
import pandas as pd
import pyarrow.dataset as ds
from scipy.stats import poisson
P=Path(__file__).resolve().parent
R=Path('/workspace/master-betting')
paths=[R/f'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50/game_logs_{s}.parquet' for s in ('2022-23','2023-24','2024-25','2025-26')]
cols=['game_id','game_date','season','player_id','team','pts','fta','ftm']
x=pd.concat([pd.read_parquet(p,columns=cols) for p in paths],ignore_index=True)
x['gid']=x.game_id.astype(str).str.zfill(10);x['date']=pd.to_datetime(x.game_date).dt.strftime('%Y-%m-%d')
# NBA 002 prefix is regular season; reject invalid records rather than guess.
x=x[x.gid.str.startswith('002')].copy()
x['team']=x.team.astype(str)
for k in ['pts','fta','ftm']:x[k]=pd.to_numeric(x[k],errors='coerce')
x=x.dropna(subset=['player_id','pts','fta','ftm','team','date'])
assert not x.duplicated(['gid','player_id']).any()
x=x[(x.pts>=0)&(x.fta>=0)&(x.ftm>=0)&(x.ftm<=x.fta)].copy()
d=ds.dataset(str(R/'research/quirky_edges/data/nba_games_pbp.parquet'))
g=d.to_table(columns=['game_id','season','date','officials','n_officials','home','away'],filter=ds.field('season').isin([2022,2023,2024,2025])).to_pandas()
g['gid']=g.game_id.astype(str).str.zfill(10);g=g[g.gid.str.startswith('002')].copy()
assert not g.gid.duplicated().any()
lookup={r.gid:r for r in g.itertuples()}
ph=defaultdict(lambda:deque(maxlen=15));th=defaultdict(lambda:deque(maxlen=20));league=deque(maxlen=200)
refsum=defaultdict(float);refn=Counter();output=[];ex=Counter();discovery=0;valid_games=set()
for date,day in x.groupby('date',sort=True):
 pending=[]
 for gid,frame in day.groupby('gid',sort=True):
  if frame.season.nunique()!=1: ex['mixed_season']+=1;continue
  season=frame.season.iloc[0]; teams=sorted(frame.team.unique()); official=lookup.get(gid)
  if len(teams)!=2:ex['not_two_teams']+=1;continue
  totals=frame.groupby('team').fta.sum().to_dict()
  crew=[]
  if official is not None and official.n_officials==3 and isinstance(official.officials,str):
   crew=official.officials.split(',')
   if len(crew)!=3 or len(set(crew))!=3 or not all(v.isdigit() for v in crew):crew=[]
   if str(official.date)!=date.replace('-','') or set([official.home,official.away])!=set(teams):crew=[];ex['official_game_mismatch']+=1
  if not crew:ex['no_valid_crew']+=1
  eligible=len(league)>=200 and all(len(th[t])>=10 for t in teams)
  if crew and eligible:
   lm=sum(league)/len(league)/2
   team_expect={t:(sum(th[t])+10*lm)/(len(th[t])+10) for t in teams}
   if season!='2025-26':
    residual=sum(totals.values())-sum(team_expect.values())
    pending.append(('refs',crew,residual));discovery+=1
   else:
    adjustment=sum(refsum[v]/(refn[v]+30) for v in crew)/3
    for r in frame.itertuples():
     prev=ph[r.player_id]
     if len(prev)<10:ex['player_insufficient_history']+=1;continue
     pts=sum(z[0] for z in prev);fta=sum(z[1] for z in prev);ftm=sum(z[2] for z in prev);n=len(prev)
     base=(fta+30)/(n+10)
     team_fta=sum(th[r.team])/len(th[r.team]);share=min(1,max(0,fta/n/team_fta)) if team_fta>0 else 0
     pct=(ftm+7.5)/(fta+10);chall=max(.1,base+.5*adjustment*share)
     output.append((gid,date,r.player_id,r.fta,base,chall,adjustment));valid_games.add(gid)
  elif not eligible:ex['insufficient_team_or_league_history']+=1
  pending.append(('game',totals,frame))
 # Same day updates only after all predictions and discovery residuals are computed.
 for typ,a,b in pending:
  if typ=='refs':
   for ref in a:refsum[ref]+=b;refn[ref]+=1
  else:
   league.append(sum(a.values()))
   for team,fta in a.items():th[team].append(float(fta))
   for r in b.itertuples():ph[r.player_id].append((float(r.pts),float(r.fta),float(r.ftm)))
if not output:
 out={'error':'No valid player-game rows', 'exclusions':dict(ex)};(P/'results.json').write_text(json.dumps(out,indent=2)+'\n');raise SystemExit(1)
z=pd.DataFrame(output,columns=['gid','date','player_id','pts','base','chall','crew_adjustment'])
rng=np.random.default_rng(660066);tests=[]
for threshold in [2,4,6]:
 y=(z.pts.to_numpy()>=threshold).astype(float)
 p=np.clip(poisson.sf(threshold-1,z.base.to_numpy()),.005,.995);q=np.clip(poisson.sf(threshold-1,z.chall.to_numpy()),.005,.995)
 ll=lambda v:-(y*np.log(v)+(1-y)*np.log1p(-v))
 delta=ll(p)-ll(q);point=float(delta.mean());cs={}
 for cluster in ['gid','date']:
  labels,ids=np.unique(z[cluster],return_inverse=True);sums=np.bincount(ids,weights=delta);counts=np.bincount(ids);n=len(labels);draw=[]
  for _ in range(100):
   w=rng.multinomial(n,np.full(n,1/n),size=100);draw.extend(((w@sums)/(w@counts)).tolist())
  draw=np.asarray(draw);cs[cluster]={'clusters':n,'ci95':np.quantile(draw,[.025,.975]).tolist(),'p_centered':float((1+np.count_nonzero(np.abs(draw-point)>=abs(point)))/10001)}
 tests.append({'threshold':threshold,'n':len(y),'hits':int(y.sum()),'hit_rate':float(y.mean()),'base_p':float(p.mean()),'chall_p':float(q.mean()),'base_logloss':float(ll(p).mean()),'chall_logloss':float(ll(q).mean()),'base_brier':float(np.mean((y-p)**2)),'chall_brier':float(np.mean((y-q)**2)),'gain':point,'clusters':cs,'p':max(cs['gid']['p_centered'],cs['date']['p_centered'])})
ps=np.array([v['p'] for v in tests]);order=np.argsort(ps)
for name,m in [('bh',1),('by',1+1/2+1/3)]:
 vals=np.minimum(1,np.minimum.accumulate((ps[order]*3*m/np.arange(1,4))[::-1])[::-1])
 for i,v in zip(order,vals):tests[i][name]=float(v)
out={'seasons':'2022-23 to 2024-25 discovery; exposed 2025-26 validation; 2026-27 sealed','raw_player_rows':len(x),'discovery_qualified_games':discovery,'discovery_officials':len(refn),'validation_player_rows':len(z),'validation_games':len(valid_games),'validation_dates':z.date.nunique(),'distinct_players':z.player_id.nunique(),'mean_crew_adjustment':float(z.crew_adjustment.mean()),'exclusions':dict(ex),'m_planned':3,'m_run':3,'tests':tests,'seed':660066}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
