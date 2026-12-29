#!/usr/bin/env python3
"""Independent small-source audit of funnel and outcome availability."""
from pathlib import Path
from datetime import datetime
import json
R=Path('/workspace/master-betting');O=Path(__file__).resolve().parent
P=R/'research/codex_nov3_nhl/capture_20261103/markets_KXNHLTOTAL.json'
S=R/'research/codex_nov3_nhl/context_20261103/nhl_schedule.json'
D=R/'research/catchup_recovery_2026_11_03/grading_v1/kalshi'
q=json.loads(P.read_text()); sch=json.loads(S.read_text());t=lambda x:datetime.fromisoformat(x.replace('Z','+00:00'))
games={g['awayTeam']['abbrev']+g['homeTeam']['abbrev']:g['startTimeUTC'] for day in sch['gameWeek'] if day['date']=='2026-11-03' for g in day['games']}
a=[x for x in q if x['floor_strike']==5.5 and x['strike_type']=='greater' and x['status']=='active']
b=[x for x in a if x['event_ticker'].removeprefix('KXNHLTOTAL-26NOV03') in games and t(x['_capture_utc'])<t(games[x['event_ticker'].removeprefix('KXNHLTOTAL-26NOV03')])]
c=[x for x in b if all(float(x[k])>0 for k in ['yes_ask_size_fp','yes_bid_size_fp']) and 0<float(x['yes_bid_dollars'])<=float(x['yes_ask_dollars'])<1 and abs(float(x['no_ask_dollars'])-(1-float(x['yes_bid_dollars'])))<1e-6]
files=[D/(x['ticker']+'.json') for x in c if (D/(x['ticker']+'.json')).is_file()]
settled=0
for f in files:
 m=json.loads(f.read_text())['market']
 if m.get('result') in ('yes','no') and m.get('settlement_ts'):settled+=1
r={'floor_5_original':sum(x.get('floor_strike')==5.0 and x.get('strike_type')=='greater' for x in q),'amended_floor_and_active':len(a),'matching_scheduled_pregame':len(b),'two_sized_sides':len(c),'unique_events':len({x['event_ticker'] for x in c}),'existing_settlement_files':len(files),'explicit_result_and_time':settled,'matches_study_funnel':len(a)==11 and len(b)==9 and len(c)==9 and len(files)==1 and settled==0,'scope':'Recomputed counts and NO complement from source; not a full independent identity, timezone, source custody, settlement provenance, or execution audit.'}
(O/'verification.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
