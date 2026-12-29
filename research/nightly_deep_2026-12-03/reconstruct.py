#!/usr/bin/env python3
"""Retrospective price-free date-batched model replay, all inputs read-only."""
import sys, json, hashlib, sqlite3
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from itertools import groupby
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from models import gamelines_certified as m
from models.history_freshness import box_totals, rates
PT=ZoneInfo('America/Los_Angeles')
def utc(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def day(s): return utc(s).astimezone(PT).date().isoformat()
def canon(s): return {'SA':'SAS','NO':'NOP','NY':'NYK','GS':'GSW','LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL','UTAH':'UTA','WAS':'WSH'}.get(s,s)
def ro(p):
 c=sqlite3.connect((ROOT/p).resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON');return c
hist=json.loads((ROOT/'research/gamelines_rebuild_2026_11_04/history_snapshot.json').read_text())
c=ro('data/master.db'); events=[]
for r in c.execute("select event_id,league,start_utc,home,away,home_abbr,away_abbr,completed,home_score,away_score,updated_at from events where league in ('nba','nhl') and start_utc >= '2026-10-21' and start_utc < '2026-12-04'"):
 r=dict(r);r['date']=day(r['start_utc'])
 if '2026-10-21'<=r['date']<='2026-12-02':events.append(r)
c.close()
# The live event table has historical holes. Supplement with cached regular-season
# NBA scoreboards and native NHL schedules, de-duplicating on PT date and teams.
# These cached schedules are retrospective identity/final sources, not proof of
# historical receipt time. Prefer master event IDs whenever they exist.
key=lambda e:(e['league'],e['date'],canon(e['home_abbr']),canon(e['away_abbr']))
have={key(e) for e in events}
for folder in ('data/raw/nba_v2/scoreboard','data/raw/nba_v2/scoreboard_updates'):
 for path in sorted((ROOT/folder).glob('2026*.json')):
  try: blob=json.loads(path.read_text())
  except (ValueError,OSError): continue
  for z in blob.get('events',[]):
   if z.get('season',{}).get('type')!=2:continue
   try:
    cc=z['competitions'][0];teams={x['homeAway']:x for x in cc['competitors']};start=z['date'];d=day(start)
    if not '2026-10-21'<=d<='2026-12-02':continue
    x=dict(event_id=str(z['id']),league='nba',start_utc=start,home=teams['home']['team'].get('displayName',''),away=teams['away']['team'].get('displayName',''),home_abbr=canon(teams['home']['team']['abbreviation']),away_abbr=canon(teams['away']['team']['abbreviation']),completed=int(bool(cc.get('status',z.get('status',{})).get('type',{}).get('completed'))),home_score=None,away_score=None,updated_at=None,date=d,identity_source=str(path.relative_to(ROOT)))
    if x['completed']:x['home_score']=float(teams['home']['score']);x['away_score']=float(teams['away']['score'])
    if key(x) not in have:events.append(x);have.add(key(x))
   except (KeyError,TypeError,ValueError,IndexError):continue
histgames={(x['date'],canon(x['home']),canon(x['away'])):x for x in hist['nhl']}
histid={k:str(x['gid']) for k,x in histgames.items()}
for path in sorted((ROOT/'data/raw/nhl_v2/schedule').glob('2026*.json')):
 try:blob=json.loads(path.read_text())
 except (ValueError,OSError):continue
 for week in blob.get('gameWeek',[]):
  for z in week.get('games',[]):
   if z.get('gameType')!=2:continue
   try:
    start=z['startTimeUTC'];d=day(start)
    if not '2026-10-21'<=d<='2026-12-02':continue
    home=canon(z['homeTeam']['abbrev']);away=canon(z['awayTeam']['abbrev'])
    gid=histid.get((d,home,away),str(z['id']))
    completed=z.get('gameState') in ('OFF','FINAL')
    historical=histgames.get((d,home,away))
    x=dict(event_id=gid,league='nhl',start_utc=start,home=home,away=away,home_abbr=home,away_abbr=away,completed=int(completed),home_score=z['homeTeam'].get('score') if completed else None,away_score=z['awayTeam'].get('score') if completed else None,updated_at=None,date=d,identity_source=str(path.relative_to(ROOT)))
    if not completed and historical and historical.get('home_score') is not None and historical.get('away_score') is not None:
     x.update(completed=1,home_score=historical['home_score'],away_score=historical['away_score'],score_source='rebuild history snapshot')
    if key(x) not in have:events.append(x);have.add(key(x))
   except (KeyError,TypeError,ValueError):continue
events.sort(key=lambda e:(e['date'],e['league'],e['start_utc']))
(OUT/'events.json').write_text(json.dumps(events,indent=2)+'\n')
all_results=[]; calibrators={}; manifests={}
for sport in ('nba','nhl'):
 hs=hist[sport]
 # Replace current season with event finals; avoid double-counting NBA/NHL native and ESPN IDs.
 hs=[x for x in hs if x['date']<'2026-10-21']
 targets=[e for e in events if e['league']==sport]
 current=[]
 for e in targets:
  x=dict(sport=sport,gid=e['event_id'],date=e['date'],season=2026,home=canon(e['home_abbr']),away=canon(e['away_abbr']),home_score=e['home_score'] if e['completed'] else None,away_score=e['away_score'] if e['completed'] else None,neutral=False)
  # Box evidence is admitted only if its mtime precedes target use; here we exclude
  # current-season box rates completely because one global panel has no per-D mtime cutoff.
  current.append(x)
 rows=m.panel(hs+current,sport)
 prevwalk=pd.read_parquet(ROOT/f'research/gamelines_rebuild_2026_11_04/{sport}_walkforward_games.parquet')
 prevwalk=prevwalk[prevwalk.date<'2026-10-21']
 prior_pred=prevwalk[prevwalk.mean_fit_cutoff.notna()].to_dict('records')
 prior_rows=[]; allout=[]; lastmonth=None; model=None
 for d,batch in groupby(rows,key=lambda r:r['date']):
  batch=list(batch)
  if d<'2026-10-21':
   prior_rows.extend([r for r in batch if r.get('home_score') is not None]);continue
  if d[:7]!=lastmonth:
   model=m.fit_mean([r for r in prior_rows if r['season']>=2024],sport);lastmonth=d[:7]
  bias=m.mean_bias(prior_pred,d[:7]);covs={x:m.covariance([r for r in prior_pred if r['season']>=2024],sport,x) for x in [False,True]}
  additions=[]
  for r in batch:
   if r['gid'] not in {e['event_id'] for e in targets}: continue
   assert r['features_asof']<d and (model is None or model['cutoff']<d)
   base=m.mean(r,model); mu=base+bias;cov,n=covs[r['early']]
   result=dict(sport=sport,gid=r['gid'],date=d,home=r['home'],away=r['away'],home_mean=float(mu[0]),away_mean=float(mu[1]),cov_hh=float(cov[0,0]),cov_aa=float(cov[1,1]),cov_ha=float(cov[0,1]),features_asof=r['features_asof'],mean_fit_cutoff=model['cutoff'] if model else None,variance_cutoff=max((p['date'] for p in prior_pred),default=None),variance_n=n,injury_context='unknown; omitted',nba_current_box_rates='omitted' if sport=='nba' else 'not applicable',home_score=r.get('home_score'),away_score=r.get('away_score'))
   allout.append(result)
   if r.get('home_score') is not None and model is not None:
    additions.append(dict(date=d,season=2026,early=r['early'],base_residual=[r['home_score']-base[0],r['away_score']-base[1]],residual=[r['home_score']-mu[0],r['away_score']-mu[1]]))
  prior_rows.extend([r for r in batch if r.get('home_score') is not None]);prior_pred.extend(additions)
 all_results.extend(allout)
 f=pd.read_parquet(ROOT/f'research/gamelines_rebuild_2026_11_04/{sport}_walkforward_contracts.parquet')
 f=f[(f.season<2026)&f.mean_fit_ready&f.variance_ready&f.outcome.isin(['win','loss'])]
 calibrators[sport]={}
 for market,sel in [('ML','home'),('SPREAD','home'),('TOTAL','over'),('TEAM_TOTAL','over')]:
  sub=f[(f.market==market)&(f.selection==sel)]
  cal=m.fit_calibration(sub[['gid','date','outcome','raw_p']].to_dict('records'))
  assert not cal.get('cutoff') or cal['cutoff']<'2026-10-21'
  calibrators[sport][market]=cal
 manifests[sport]=dict(schedule=len(targets),forecasts=len(allout),completed=sum(x['home_score'] is not None for x in allout),history_rows=len(hs),current_nba_box_rates_used=0)
(OUT/'distributions.json').write_text(json.dumps(all_results,indent=2,allow_nan=False)+'\n')
(OUT/'prior_calibrators.json').write_text(json.dumps(calibrators,indent=2,allow_nan=False)+'\n')
(OUT/'reconstruction_manifest.json').write_text(json.dumps(manifests,indent=2)+'\n')
print(json.dumps(manifests,indent=2))
