#!/usr/bin/env python3
import os,sys,json,csv,re,shutil,collections
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';J=F/'jobs'
MAX='2026-12-26'
def safe(p):
 p=Path(p)
 for z in [p,p.resolve()]:
  s=str(z).lower()
  assert not any(x in s for x in ['.db','.sqlite','-wal','-shm','api_key',':8787']),z
 assert p.suffix in ['.parquet','.jsonl','.json','.csv','.md'],p
 return p

def put(root,src,dst=None):
 src=safe(src);dst=Path(root)/(dst or src.name);dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.exists():dst.unlink()
 try:os.link(src,dst)
 except OSError:shutil.copy2(src,dst)

def jsonl(root,src,dst,keys,keep=None):
 src=safe(src);out=Path(root)/dst;out.parent.mkdir(parents=True,exist_ok=True)
 n=drop=0
 with open(src) as f,open(out,'w') as o:
  for l in f:
   try:x=json.loads(l)
   except:continue
   dt=next((str(x[k])[:10] for k in keys if x.get(k) is not None),None)
   if not dt or not re.match(r'^\d{4}-\d\d-\d\d$',dt) or dt>MAX:
    drop+=1;continue
   if keep:x={k:x.get(k) for k in keep}
   else:x={k:v for k,v in x.items() if not any(b in k.lower() for b in ['star_absent','co_star','cla-093','ctg_team'])}
   o.write(json.dumps(x,separators=(',',':'))+'\n');n+=1
 print(dst,n,'dropped',drop)

def timing():
 B=J/'afl13_stage'/'timing';B.mkdir(parents=True,exist_ok=True)
 A=J/'afl12_inputs'
 for n in ['contracts.parquet','quote_events.parquet','sportsbook_sequences.parquet']:put(B,A/n)
 for n in ['event_consensus.parquet','snapshot_consensus.parquet']:put(B,Path('/tmp/afl10_stage')/n)
 for n in ['nightly_metadata.parquet','quote_metadata.parquet']:put(B,Path('/tmp/afl11_stage')/n)
 put(B,J/'afl7_inputs/team_mapping.json')
 put(B,R/'research/freebuff_runs/xres037_work/panel_settled.parquet','original_panel.parquet')
 put(B,R/'research/strategy_lab/exp172_nfl_sides.parquet','original_nfl_candles.parquet')
 put(B,R/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet','original_college.parquet')
 put(B,R/'research/model_continuous/nightly_2026-12-09/joined.parquet','original_nightly.parquet')
 jsonl(B,J/'afl4_priced_inputs/track_b_nba/nba_feat.jsonl','nba_feat.jsonl',['d'],['id','ts','d','h','a'])
 jsonl(B,J/'afl4_priced_inputs/track_b_nhl/feat.jsonl','nhl_feat.jsonl',['d'])
 jsonl(B,J/'afl4_priced_inputs/track_b_nhl/g_2026.jsonl','nhl_g_2026.jsonl',['d'],['gid','d','h','a'])
 put(B,R/'research/freebuff_runs/ext007_work/nba_feat.parquet','ext007_nba_feat.parquet')
 for sp in ['nba','nfl','nhl','ncaab','ncaaf']:
  put(B,R/f'data/odds_api_historical/events/sport={sp}/events.parquet',f'events_{sp}.parquet')
  for kind in ['open','close','close_alts']:
   d=R/f'data/odds_api_historical/event_odds/sport={sp}/kind={kind}'
   if not d.is_dir():continue
   if kind=='close_alts' and sp!='nfl':continue
   for p in sorted(d.glob('*.parquet')):
    put(B,p,f'event_odds/{sp}/{kind}/{p.name}')
 # Extract only scheduled NHL start metadata; discard future games and all outcomes.
 rows={}
 for p in sorted((R/'data/raw/nhl_v2/schedule').glob('*.json')):
  if p.stem>MAX:continue
  x=json.load(open(safe(p)))
  for day in x.get('gameWeek',[]):
   dt=day.get('date')
   if not dt or dt>MAX:continue
   for g in day.get('games',[]):
    h=(g.get('homeTeam') or {}).get('abbrev');a=(g.get('awayTeam') or {}).get('abbrev')
    st=g.get('startTimeUTC')
    if h and a and st:
     k=(dt,h,a,st);rows[k]=dict(d=dt,h=h,a=a,start=st,gid=g.get('id'))
 with open(B/'nhl_schedule.jsonl','w') as f:
  for x in rows.values():f.write(json.dumps(x)+'\n')
 # NFL scheduled kickoff is Eastern Time.
 with open(safe(R/'data/raw/nfl_games.csv'),newline='') as f,open(B/'nfl_schedule.jsonl','w') as o:
  for x in csv.DictReader(f):
   if x['gameday'] and '2026-08-01'<=x['gameday']<=MAX:
    o.write(json.dumps(dict(d=x['gameday'],h=x['home_team'],a=x['away_team'],time=x['gametime']))+'\n')
 # College schedule metadata only.
 cf=[]
 with open(safe(J/'afl12_hist_raw/data/raw/cfb/games.jsonl')) as f:
  for l in f:
   x=json.loads(l)
   if str(x.get('date',''))[:10]>MAX:continue
   ts=[t for t in x.get('teams',[])]
   cf.append({k:x.get(k) for k in x if k in ['event','date','start','start_time','startDate','start_utc','time','kickoff']} | {'teams':[{k:t.get(k) for k in ['abbr','name','home','displayName'] if k in t} for t in ts]})
 with open(B/'cfb_schedule.jsonl','w') as f:
  for x in cf:f.write(json.dumps(x)+'\n')
 print('timing bytes',sum(p.stat().st_size for p in B.rglob('*') if p.is_file()))

if __name__=='__main__':
 for a in sys.argv[1:]:globals()[a]()
