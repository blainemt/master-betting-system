#!/usr/bin/env python3
"""Read-only coverage and public market-status audit of post-freeze sources."""
import collections, datetime as dt, gzip, json, time
from pathlib import Path
import requests
UTC=dt.timezone.utc
now=dt.datetime.now(UTC)
schedule=json.loads(Path('research/model_continuous/round_47/schedule_check.json').read_text())
finals=[e for row in schedule['rows'] for e in row.get('started',[]) if e.get('completed')]
with gzip.open('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz','rt') as f: paper=json.load(f)
parse=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
started=[r for r in paper['candidates_included'] if parse(r['start_utc']) <= now]
finalids={e['id'] for e in finals}
markers=('RADFORD','LOWELL','NIAGARA','MERRIMACK','COLGATE','NEW HAVEN','MITCHELL MARINERS','RADUML','NIAGMAI','MERM','MRMK','MITNEW','LOYOLA CHICAGO','MASSACHUSETTS MINUTEMEN','LOYUMASS','DARTMOUTH','APP STATE','APPSTATE','DARTAPP','CANISIUS','CANUIC','UIC FLAMES')
files=sorted(Path('data/real_bets').rglob('*.json'))+[Path('data/real_kalshi_combos.jsonl')]
hits=[]
for p in files:
 try:s=p.read_text().upper()
 except (OSError,UnicodeError):continue
 for line in s.splitlines():
  if ('26NOV29' in line or '2026-11-29' in line) and any(m in line for m in markers):hits.append(str(p));break
# Market status for the recorded included paper candidates on started post-T0
# games, and for recorded NFL ticket legs with paper p and a 10 AM kickoff.
tickers={r['ticker'] for r in started}
ticket_tickers=set()
for p in Path('data/real_bets').glob('*nov29_NFL*json'):
 data=json.loads(p.read_text())
 for r in data.get('legs',[]):
  if r.get('paper_model_p') is not None and '10:00 AM PT' in r.get('kickoff',''):
   ticket_tickers.add(r['ticker'])
nba_tickets=set()
for p in Path('data/real_bets').glob('*nov29_NBA*json'):
 data=json.loads(p.read_text())
 for r in data.get('legs',[]):
  if r.get('model_p') is not None and '12:30 PM PT' in r.get('tip_pt',''):
   nba_tickets.add(r['ticker'])
tickers |= ticket_tickers | nba_tickets
markets={};errors=[]
tickers=sorted(tickers)
for i in range(0,len(tickers),100):
 chunk=tickers[i:i+100]
 try:
  r=requests.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(chunk),'limit':1000},timeout=20)
  r.raise_for_status()
  for m in r.json().get('markets',[]):markets[m['ticker']]=m
 except Exception as e: errors.append({'chunk':i//100,'error':str(e).split(' for url:')[0]})
 time.sleep(.15)
settled=[{'ticker':t,'status':m.get('status'),'result':m.get('result'),'settlement_ts':m.get('settlement_ts')} for t,m in markets.items() if m.get('status') in ('settled','finalized') or m.get('result') in ('yes','no','scalar')]
result={'checked_at_utc':dt.datetime.now(UTC).isoformat(),'schedule_final_games':finals,'paper_freeze_pt':paper['frozen_at_pt'], 'paper_included_matching_final_event_ids':sum(str(x.get('event_id')) in finalids for x in paper['candidates_included']), 'paper_started_rows_by_game':dict(collections.Counter(f"{r['league']} {r['game']}" for r in started)), 'real_bet_json_and_combo_files_searched':len(files),'final_game_same_line_matches':hits,'search_limit':'Name and partial ticker text search, not a complete ticker mapping. Other sources and untimed legs may exist.', 'market_audit':{'method':'public read-only Kalshi market GET, 100 unique tickers per request; started included paper candidates plus 10 AM NFL ticket legs with paper p and 12:30 PM NBA ticket legs with model p','paper_and_ticket_unique_tickers_requested':len(tickers),'nfl_ticket_unique_tickers':len(ticket_tickers),'nba_ticket_unique_tickers':len(nba_tickets),'returned':len(markets),'status_counts':dict(collections.Counter(str(m.get('status')) for m in markets.values())),'result_or_settled':settled,'errors':errors},'graded_file_mtime_utc':dt.datetime.fromtimestamp(Path('research/strategy_lab/real_legs_graded.json').stat().st_mtime,UTC).isoformat()}
Path('research/model_continuous/round_47/source_audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
