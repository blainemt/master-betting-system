#!/usr/bin/env python3
"""Bounded, indexed read-only inventory. Does not scan live quote tables."""
from pathlib import Path
import datetime as dt, glob, json, sqlite3
from collections import defaultdict
import pandas as pd
D=Path(__file__).resolve().parent; ROOT=D.parents[1]
def ro(name):return sqlite3.connect('file:'+str(ROOT/'data'/name)+'?mode=ro',uri=True,timeout=10)
def iso(s):
 try:return dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
 except (TypeError,ValueError):return None
summary=[]
for p in sorted(D.glob('markets_KX*.jsonl')):
 count=0; events=set(); start=[]; statuses=defaultdict(int)
 with p.open() as f:
  for line in f:
   x=json.loads(line); count+=1;events.add(x['event_ticker']);statuses[x.get('result','')]+=1
   if x.get('occurrence_datetime'):start.append(x['occurrence_datetime'])
 summary.append({'file':p.name,'markets':count,'events':len(events),'first_occurrence':min(start,default=None),'last_occurrence':max(start,default=None),'results':dict(statuses)})
# Data/cbb snapshot receipts: occurrence_datetime is only a metadata proxy.
snaps=defaultdict(lambda:{'files':0,'market_rows':0,'receipt_before_occurrence':0,'receipt_after_or_missing':0,'first':None,'last':None})
for p in glob.glob(str(ROOT/'data/cbb/kalshi/*.json')):
 x=json.load(open(p));t=iso(x.get('fetched_at')); markets=x.get('response',{}).get('markets',[])
 if not markets:continue
 s=markets[0]['ticker'].split('-')[0];z=snaps[s];z['files']+=1;z['market_rows']+=len(markets)
 z['first']=min(z['first'] or x['fetched_at'],x['fetched_at']);z['last']=max(z['last'] or x['fetched_at'],x['fetched_at'])
 for m in markets:
  st=iso(m.get('occurrence_datetime'))
  if t and st and t<st:z['receipt_before_occurrence']+=1
  else:z['receipt_after_or_missing']+=1
cbb=pd.read_parquet(ROOT/'data/cbb/games.parquet'); cfb=pd.read_pickle(ROOT/'models/v2/cfb/panel.pkl')
results=[]
for sport,ids in [('cbb',cbb[cbb.final].sort_values('start_utc').game_id.astype(str).drop_duplicates().tail(200).tolist()),('cfb',cfb.sort_values('date').event.astype(str).drop_duplicates().tail(200).tolist())]:
 for database,table in [('snapshots.db','kalshi_ladder_snapshot'),('master.db','quotes')]:
  con=ro(database); rows=0;pregame=0;events=0;first=None;last=None
  for event in ids:
   if table=='quotes':data=con.execute('SELECT fetched_at,pregame FROM quotes INDEXED BY quotes_snapshot WHERE event_id=? AND book IN (?,?)',(event,'Kalshi','kalshi')).fetchall()
   else:data=con.execute('SELECT fetched_at,start_utc FROM kalshi_ladder_snapshot INDEXED BY kalshi_ladder_event_time WHERE event_id=?',(event,)).fetchall()
   if data:events+=1
   for a,b in data:
    rows+=1; first=min(first or a,a);last=max(last or a,a)
    pregame+=bool(b==1 if table=='quotes' else iso(a) and iso(b) and iso(a)<iso(b))
  results.append(dict(sport=sport,db=database,table=table,sampled_event_ids=len(ids),matched_event_ids=events,rows=rows,pregame_rows=pregame,first=first,last=last));con.close()
con=ro('game_lines.db');gl=con.execute("SELECT sport,count(*) FROM game_events WHERE sport IN ('CFB','CBB','NCAAF','NCAAB') GROUP BY sport").fetchall();con.close()
obj={'kalshi_market_lists':summary,'cbb_kalshi_snapshot_receipts':dict(snaps),'indexed_event_samples':results,'game_lines_college_events':gl,
 'cbb_games':cbb.groupby('season').agg(games=('game_id','size'),finals=('final','sum'),first=('game_day','min'),last=('game_day','max'),valid_boxes=('box_valid','sum')).reset_index().to_dict('records'),
 'cfb_player_panel_events':{str(k):int(v) for k,v in cfb.groupby('season').event.nunique().items()}}
(D/'inventory.json').write_text(json.dumps(obj,indent=2,default=str)+'\n')
print(json.dumps(obj,indent=2,default=str))
