"""Bounded, read-only historical adapters. Reconstructed panels NEVER certify.

Only identity, dates and outcomes are loaded from caches. Cached engineered
predictors, target minutes, final ratings and closing prices are excluded.
"""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import gzip
import json
import math
import sqlite3

import numpy as np
import pandas as pd
from .core import Feature, sha256

ROOT=Path(__file__).resolve().parents[2]
PROP_LINES={
 'nba':{'points':(9.5,19.5),'rebounds':(3.5,7.5),'assists':(2.5,5.5),'threes':(.5,2.5),'pra':(19.5,34.5)},
 'nhl':{'sog':(1.5,3.5),'points':(.5,1.5)},
 'ncaab':{'points':(9.5,19.5),'rebounds':(3.5,7.5),'assists':(2.5,5.5),'threes':(.5,2.5)},
 'nfl':{'pass_yds':(174.5,249.5),'rush_yds':(24.5,69.5),'reception_yds':(24.5,69.5),'receptions':(2.5,5.5)},
 'cfb':{'pass_yds':(174.5,249.5),'rush_yds':(24.5,69.5),'reception_yds':(24.5,69.5),'receptions':(2.5,5.5)}}
FEATURE_NAMES=['history_n','mean5','mean20','std20','opportunity20','rate20','home','rest_days','line']


def readonly(path):
 c=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=5)
 c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON')
 return c


def file_manifest(paths):
 return [{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':sha256(p)} for p in paths]


def prop_raw(sport,stat):
 paths=[]
 if sport in ('nba','nhl'):
  p=ROOT/f'data/projection_cache/{sport}_raw.pkl';paths.append(p)
  d=pd.read_pickle(p)
  if stat=='pra':d[stat]=d.points+d.rebounds+d.assists
  d=d[['gid','pid','date','team','home','opportunity',stat]].copy()
 elif sport=='ncaab':
  col={'threes':'three_point_field_goals_made'}.get(stat,stat)
  chunks=[]
  for p in sorted((ROOT/'data/cbb').glob('player_box_*.parquet')):
   paths.append(p)
   a=pd.read_parquet(p,columns=['game_id','athlete_id','game_date','team_id','minutes',col])
   a=a.rename(columns={'game_id':'gid','athlete_id':'pid','game_date':'date','team_id':'team','minutes':'opportunity',col:stat})
   a['home']=0.;chunks.append(a)
  d=pd.concat(chunks,ignore_index=True);del chunks
 elif sport=='nfl':
  # The retained outcome panel is used as LABELS ONLY. No cached predictors.
  p=ROOT/'models/v2/nfl/artifacts/p0/features.pkl.gz';paths.append(p)
  d=pd.read_pickle(p)
  market={'pass_yds':'player_pass_yds','rush_yds':'player_rush_yds','reception_yds':'player_reception_yds','receptions':'player_receptions'}[stat]
  d=d.loc[d.market.eq(market),['game_id','player_id','date','team','home','y']].copy()
  d=d.rename(columns={'game_id':'gid','player_id':'pid','y':stat});d['opportunity']=1.
 else:
  p=ROOT/'data/raw/cfb/players.jsonl';paths.append(p);rows=[]
  field={'reception_yds':'player_reception_yds','receptions':'player_receptions','pass_yds':'player_pass_yds','rush_yds':'player_rush_yds'}[stat]
  with p.open() as f:
   for line in f:
    r=json.loads(line)
    if r.get(field) is None:continue
    rows.append({'gid':r['event'],'pid':r['player_id'],'date':r['date'],'team':r['team'],'home':0.,'opportunity':1.,stat:r[field]})
  d=pd.DataFrame(rows)
 d=d.dropna(subset=['gid','pid','date',stat])
 d['date']=d.date.astype(str).str[:10]
 d=d[d.date.le('2026-11-04')].copy()
 d['gid']=d.gid.astype(str);d['pid']=d.pid.astype(str)
 # Different cache versions may contain duplicate player-game rows. Never count
 # them twice; conflicting labels fail instead of choosing a convenient result.
 conflict=d.groupby(['gid','pid'],observed=True)[stat].nunique().gt(1)
 if conflict.any():raise ValueError('conflicting player outcomes')
 d=d.drop_duplicates(['gid','pid']).sort_values(['pid','date','gid']).reset_index(drop=True)
 return d,file_manifest(paths)


def props(sport,stat):
 raw,manifest=prop_raw(sport,stat)
 # No same-date result enters any predictor. Two-day publication proxy is
 # deliberately conservative, but is NOT proof of historical ingestion time.
 pieces=[]
 for pid,a in raw.groupby('pid',sort=False,observed=True):
  days=np.asarray(a.date,dtype='datetime64[D]');target=a[stat].to_numpy(dtype=float)
  opp=a.opportunity.to_numpy(dtype=float)
  ix=np.searchsorted(days,days-np.timedelta64(1,'D'),side='left')
  keep=ix>=3
  if not keep.any():continue
  n=np.maximum(ix,1);lo5=np.maximum(0,ix-5);lo20=np.maximum(0,ix-20)
  cs=np.r_[0.,np.cumsum(target)];cs2=np.r_[0.,np.cumsum(target**2)]
  cm=np.r_[0.,np.cumsum(np.nan_to_num(opp,nan=0.))]
  mean=(cs[ix]-cs[lo20])/np.maximum(1,ix-lo20)
  var=np.maximum(0.,(cs2[ix]-cs2[lo20])/np.maximum(1,ix-lo20)-mean**2)
  opportunity=(cm[ix]-cm[lo20])/np.maximum(1,ix-lo20)
  previous=days[np.maximum(0,ix-1)]
  z=a.copy();z['history_n']=np.minimum(ix,100)
  z['mean5']=(cs[ix]-cs[lo5])/np.maximum(1,ix-lo5);z['mean20']=mean
  z['std20']=np.sqrt(np.maximum(var,1.));z['opportunity20']=opportunity
  z['rate20']=mean/np.maximum(opportunity,1.)
  z['rest_days']=np.minimum(60,(days-previous).astype(int))
  z['prior_available_at']=(previous+np.timedelta64(2,'D')).astype(str)
  pieces.append(z.loc[keep])
 d=pd.concat(pieces,ignore_index=True);del raw,pieces
 # Discard raw labels/opportunity/identity fields before expanding rungs.
 # Retaining wide copies of every player-game made the old NCAAB adapter
 # exceed the shared-box RSS budget, despite its small parquet inputs.
 d=d[['gid','pid','date','prior_available_at',stat]+[c for c in FEATURE_NAMES if c!='line']].copy()
 d['sport']=sport;d['event_id']=d.gid;d['market']='prop_'+stat;d['side']='over'
 d['captured_at']=d.date+'T12:00:00+00:00';d['start_at']=d.date+'T20:00:00+00:00'
 day=pd.to_datetime(d.date,utc=True)
 d['label_end']=(day+pd.Timedelta(days=1,hours=6)).astype(str)
 d['label_known_at']=(day+pd.Timedelta(days=2)).astype(str)
 d['evidence']='reconstructed_participant_conditional'
 cols=['row_id','sport','event_id','market','side','captured_at','start_at','label_end','label_known_at','evidence','prior_available_at','y','date','pid']+FEATURE_NAMES
 prefix=sport+':'+d.gid+':'+d.pid+':'+stat+':'
 target=d.pop(stat).to_numpy(dtype='float32');d=d.drop(columns='gid')
 for c in FEATURE_NAMES:
  if c!='line':d[c]=d[c].astype('float32')
 # Shared categorical dictionaries survive concat; repeated ISO timestamps
 # otherwise account for hundreds of MB of Python strings.
 for c in d.select_dtypes(include=['object']).columns:
  d[c]=pd.Categorical(d[c],ordered=(c=='date'))
 result=[]
 for line in PROP_LINES[sport][stat]:
  a=d.copy();a['line']=np.float32(line);a['y']=(target>line).astype('int8')
  a['row_id']=prefix+str(line)
  result.append(a)
 del d,prefix,target
 d=pd.concat(result,ignore_index=True)[cols].sort_values(['captured_at','row_id']).reset_index(drop=True)
 del result
 features=[Feature(c,'prior_player_outcomes' if c!='line' else 'contract_strike',
                   'prior_available_at' if c!='line' else 'captured_at',
                   'strict_prior: max 20 observations available two days after source game; no current outcome/opportunity' if c!='line' else 'contract: fixed diagnostic strike') for c in FEATURE_NAMES]
 return d,features,manifest


def games_raw(sport):
 paths=[];rows=[]
 if sport=='nba':
  p=ROOT/'data/nba_factors/team_games.pkl';paths.append(p);d=pd.read_pickle(p)
  d=d.sort_values('home',ascending=False,kind='stable').drop_duplicates('gid')
  rows=[dict(gid=str(r.gid),date=str(r.date)[:10],home=str(r.team),away=str(r.opp),hs=float(r.pts),aws=float(r.opp_pts)) for r in d.itertuples()]
 elif sport=='nhl':
  # Retained official panel avoids reparsing thousands of large play-by-play files.
  p=ROOT/'research/overnight_nov3/nhl_fb_round_2/nhl_panel.jsonl.gz';paths.append(p)
  with gzip.open(p,'rt') as f:
   for line in f:
    r=json.loads(line);rows.append(dict(gid=str(r['gid']),date=r['date'],home=r['home'],away=r['away'],hs=float(r['home_score']),aws=float(r['away_score'])))
 elif sport=='ncaab':
  p=ROOT/'data/cbb/games.parquet';paths.append(p)
  d=pd.read_parquet(p,columns=['game_id','game_day','home_id','away_id','home_score','away_score','final'])
  rows=[dict(gid=str(r.game_id),date=r.game_day,home=str(r.home_id),away=str(r.away_id),hs=float(r.home_score),aws=float(r.away_score)) for r in d[d.final].itertuples()]
 elif sport=='nfl':
  p=ROOT/'data/raw/nfl_games.csv';paths.append(p)
  d=pd.read_csv(p,usecols=['game_id','gameday','home_team','away_team','home_score','away_score'])
  rows=[dict(gid=r.game_id,date=r.gameday,home=r.home_team,away=r.away_team,hs=float(r.home_score),aws=float(r.away_score)) for r in d.dropna().itertuples()]
 else:
  p=ROOT/'data/raw/cfb/games.jsonl';paths.append(p)
  with p.open() as f:
   for line in f:
    r=json.loads(line)
    if not r['completed'] or len(r['teams'])!=2:continue
    h=next((t for t in r['teams'] if t['home']),r['teams'][0]);a=next(t for t in r['teams'] if t['id']!=h['id'])
    rows.append(dict(gid=str(r['event']),date=r['date'],home=str(h['id']),away=str(a['id']),hs=float(h['score']),aws=float(a['score'])))
 d=pd.DataFrame(rows).drop_duplicates(['date','home','away'])
 d=d[d.date.le('2026-11-04') & d.date.ge('2020-01-01')].copy()
 return d.sort_values(['date','gid']),file_manifest(paths)


def games(sport,market):
 raw,manifest=games_raw(sport);state=defaultdict(list);out=[]
 default={'nba':112.,'nhl':3.,'ncaab':72.,'nfl':23.,'cfb':28.}[sport]
 sd={'nba':16.,'nhl':2.5,'ncaab':17.,'nfl':14.,'cfb':21.}[sport]
 for r in raw.itertuples(index=False):
  cutoff=(pd.Timestamp(r.date)-pd.Timedelta(days=1)).strftime('%Y-%m-%d')
  hh=[x for x in state[r.home] if x[0]<cutoff][-20:];aa=[x for x in state[r.away] if x[0]<cutoff][-20:]
  mean=lambda h,i:float(np.mean([x[i] for x in h])) if h else default
  hfor,hagainst,afor,aagainst=mean(hh,1),mean(hh,2),mean(aa,1),mean(aa,2)
  hm=(hfor+aagainst)/2;am=(afor+hagainst)/2
  prev=max([x[0] for x in hh+aa],default='1900-01-01')
  # The diagnostic ladder is fixed ex ante, never chosen using this game's score.
  lines={'moneyline':[0.],'spread':[-.5,-6.5,6.5] if sport!='nhl' else [-1.5,1.5],
         'total':[default*2-.5,default*2+sd-.5],
         'team_total':[default-.5,default+sd/2-.5]}[market]
  for line in lines:
   target=r.hs-r.aws+line if market in ('moneyline','spread') else (r.hs+r.aws-line if market=='total' else r.hs-line)
   if target==0:continue
   out.append(dict(row_id=f'{sport}:{r.gid}:{market}:{line}',sport=sport,event_id=r.gid,market=market,
     side='home' if market in ('moneyline','spread') else 'over',line=line,y=int(target>0),date=r.date,
     captured_at=r.date+'T12:00:00+00:00',start_at=r.date+'T20:00:00+00:00',
     label_end=str(pd.Timestamp(r.date,tz='UTC')+pd.Timedelta(days=1,hours=6)),
     label_known_at=str(pd.Timestamp(r.date,tz='UTC')+pd.Timedelta(days=2)),
     prior_available_at=str(pd.Timestamp(prev,tz='UTC')+pd.Timedelta(days=2)),
     evidence='reconstructed_fixed_strike',history_n=min(len(hh),len(aa)),
     home_for=hfor,home_against=hagainst,away_for=afor,away_against=aagainst,
     margin_mean=hm-am,total_mean=hm+am,team_mean=hm,
     home_rest=min(60,(pd.Timestamp(r.date)-pd.Timestamp(hh[-1][0])).days) if hh else 60,
     away_rest=min(60,(pd.Timestamp(r.date)-pd.Timestamp(aa[-1][0])).days) if aa else 60))
  state[r.home].append((r.date,r.hs,r.aws));state[r.away].append((r.date,r.aws,r.hs))
 cols=['history_n','home_for','home_against','away_for','away_against','margin_mean','total_mean','team_mean','home_rest','away_rest','line']
 d=pd.DataFrame(out)
 for c in cols:d[c]=d[c].astype('float32')
 features=[Feature(c,'prior_team_scores' if c!='line' else 'contract_strike',
                   'prior_available_at' if c!='line' else 'captured_at',
                   'strict_prior: earlier games only with two-day publication delay' if c!='line' else 'contract: fixed diagnostic strike') for c in cols]
 return d,features,manifest
