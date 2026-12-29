#!/usr/bin/env python3
"""Independently check fixed cohort and downloaded response integrity, without network."""
import json,hashlib
from pathlib import Path
from datetime import datetime
from collections import Counter
R=Path('/workspace/master-betting');O=R/'research/codex_buckwild_2026-11-17/lanes/fc_signals_allsports/round_136'
z=json.loads((O/'results.json').read_text()); q=json.loads((R/'research/codex_nov3_nhl/capture_20261103/markets_KXNHLTOTAL.json').read_text()); s=json.loads((R/'research/codex_nov3_nhl/context_20261103/nhl_schedule.json').read_text())
def t(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
games={g['awayTeam']['abbrev']+g['homeTeam']['abbrev']:g for d in s['gameWeek'] if d['date']=='2026-11-03' for g in d['games']}
by={x['ticker']:x for x in q}; errors=[]
for r in z['rows']:
 a=by[r['ticker']]; key=a['event_ticker'].split('26NOV03',1)[1];g=games[key]
 assert r['game_id']==g['id'] and a['floor_strike']==5.5 and a['strike_type']=='greater' and a['status']=='active' and t(a['_capture_utc'])<t(g['startTimeUTC'])
 assert float(a['yes_bid_size_fp'])>0 and float(a['yes_ask_size_fp'])>0
 assert 0<float(a['yes_bid_dollars'])<=float(a['yes_ask_dollars'])<1
 assert abs(float(a['no_ask_dollars'])-(1-float(a['yes_bid_dollars'])))<1e-6
for r in z['requests']:
 if 'file' in r:
  b=(O/r['file']).read_bytes(); assert hashlib.sha256(b).hexdigest()==r['sha256']
  o=json.loads(b);assert str(o['id']) in r['file']
  assert not any(k in o for k in ('actualStartTimeUTC','actualStartTime','puckDropTimeUTC'))
assert len(z['rows'])==9 and len(set(x['ticker'] for x in z['rows']))==9
assert Counter(x['status'] for x in z['requests'])=={200:18,403:9}
assert sum(x['verified_settlement'] for x in z['rows'])==0 and sum(x['verified_actual_start'] for x in z['rows'])==0
out={'verified_n':9,'http_200_nhl':18,'http_403_kalshi':9,'quote_price_size_schedule':True,'raw_response_hashes_match':True,'supported_root_actual_time_fields_present':0,'eligible':0,'caveats':'Checks only saved root keys; cannot prove first receipt, source integrity or fill.'}
(O/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
