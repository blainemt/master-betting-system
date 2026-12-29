#!/usr/bin/env python3
"""Price-free fixed Elo margin/rest model, daily walk-forward; paper only."""
import heapq, math, json, sqlite3, hashlib, itertools
from pathlib import Path
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from collections import defaultdict
import numpy as np, pandas as pd
from scipy.special import ndtr
P=Path(__file__).resolve().parent
ROOT=P.parents[3]
G=P/'games_snapshot.parquet'
if (P/'forecasts_frozen.jsonl').exists():
 raise SystemExit('Frozen forecasts already exist; refusing to overwrite them.')
g=pd.read_parquet(G).copy()
g['tip']=pd.to_datetime(g.start_utc,utc=True)
g['day']=g.tip.dt.tz_convert('America/New_York').dt.date
assert not g.game_id.duplicated().any()
# No input modifications; score prior season and current season only. Earlier seasons warm the ratings.
g=g[g.tip.notna()].sort_values(['day','tip','game_id'])
r=defaultdict(lambda:1500.); e=defaultdict(lambda:1500.); last={}; hw=0; hn=0; q=[]; seq=0; old_season=None
rows=[]; upcoming=[]
now=datetime.now(timezone.utc)
for day,today in g.groupby('day',sort=True):
 if day > datetime(2026,12,6).date(): break
 cutoff=datetime.combine(day,datetime.min.time(),ZoneInfo('America/New_York')).astimezone(timezone.utc)
 while q and q[0][0] < cutoff:
  _,_,z=heapq.heappop(q)
  h,a=int(z.home_id),int(z.away_id); y=int(z.home_score>z.away_score)
  diff=r[h]-r[a]+(0 if z.neutral else 65)
  ph=1/(1+10**(-diff/400))
  dr=20*min(2.5,math.sqrt(abs(z.home_score-z.away_score)+1)/2.5)*(y-ph)
  r[h]+=dr;r[a]-=dr
  pe=1/(1+10**(-(e[h]-e[a]+(0 if z.neutral else 65))/400))
  de=20*(y-pe);e[h]+=de;e[a]-=de
  last[h]=z.day;last[a]=z.day;hw+=y;hn+=1
 season=int(today.iloc[0].season)
 if old_season is not None and season!=old_season:
  assert not q, 'season change with unprocessed results'
  for t in list(r):r[t]=1500+.75*(r[t]-1500)
  for t in list(e):e[t]=1500+.75*(e[t]-1500)
 old_season=season
 for z in today.itertuples(index=False):
  h,a=int(z.home_id),int(z.away_id)
  # Unknown rest is neutral. Rest uses strictly earlier processed game dates.
  hr=min(7,(day-last[h]).days) if h in last else None
  ar=min(7,(day-last[a]).days) if a in last else None
  rest=0 if hr is None or ar is None else max(-3,min(3,hr-ar))*.5
  diff=r[h]-r[a]+(0 if z.neutral else 65)+16*rest
  p=1/(1+10**(-diff/400)); base=(hw+1)/(hn+2)
  ep=1/(1+10**(-(e[h]-e[a]+(0 if z.neutral else 65))/400))
  d={'game_id':int(z.game_id),'season':season,'day':str(day),'start_utc':z.tip.isoformat(),'home':z.home_display,'away':z.away_display,'home_id':h,'away_id':a,'neutral':bool(z.neutral),'p_model':p,'p_elo':ep,'p_home_rate':base,'mean_margin':diff/16,'home_rest_days':hr,'away_rest_days':ar,'training_games':hn,'training_cutoff_utc':cutoff.isoformat()}
  if bool(z.final) and pd.notna(z.home_score) and pd.notna(z.away_score) and z.home_score!=z.away_score:
   d.update(y=int(z.home_score>z.away_score),home_score=float(z.home_score),away_score=float(z.away_score))
   if season>=2026:rows.append(d)
   # A conservative six hours after scheduled tip and strictly before day's midnight.
   seq+=1;heapq.heappush(q,(z.tip.to_pydatetime()+timedelta(hours=6),seq,z))
  elif not bool(z.final):
   slate=z.tip.tz_convert('America/Los_Angeles').date()
   if slate in (datetime(2026,12,4).date(),datetime(2026,12,5).date()) and z.tip.to_pydatetime()>now:
    upcoming.append({**d,'slate_pt':str(slate),'paper_only':True,'model_id':'wf_elo_margin_rest_v1'})
# Do not use results from Dec 4 for Dec 5 frozen forecasts: no such results in snapshot; assert explicitly.
assert not any(z['day']>='2026-12-04' for z in rows)
created=datetime.now(timezone.utc).isoformat()
sha=hashlib.sha256(G.read_bytes()).hexdigest()
with (P/'forecasts_frozen.jsonl').open('w') as f:
 for x in upcoming:
  x['created_at']=created;x['games_snapshot_sha256']=sha
  assert datetime.fromisoformat(x['start_utc'])>datetime.fromisoformat(created)
  f.write(json.dumps(x,sort_keys=True)+'\n')
print('FROZEN',len(upcoming),created,flush=True)
pd.DataFrame(rows).to_csv(P/'walkforward_games.csv',index=False)
# Extract independently recorded closest pre-tip within 15m; observed-time proxies, not guaranteed final close.
con=sqlite3.connect('file:'+str(ROOT/'data/game_lines.db')+'?mode=ro',uri=True)
market=pd.read_sql_query("""select e.source_event_id as game_id,l.market,l.line,l.home_price,l.away_price,l.fetched_at,l.notes,l.book_or_source,l.home,l.away from game_lines l join game_events e on l.event_key=e.event_key where l.sport='CBB' and l.is_close=1 and l.closing_status='last_observed_pregame_within_15m' and l.price_assumed=0 and l.market in ('moneyline','spread')""",con)
market.to_csv(P/'market_candidates.csv',index=False)
