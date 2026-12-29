#!/usr/bin/env python3
"""Read-only slate context for Dec 27 from forward-logger logs (no DB access)."""
import json, collections
FL='/workspace/master-betting/research/nba_specialist/forward_logger/logs/2026-12-27/'
J=lambda f:[json.loads(x) for x in open(FL+f)]
inj,lu,ln,lad=J('injuries.jsonl'),J('lineups.jsonl'),J('lines.jsonl'),J('ladder.jsonl')
print('LAD KEYS',list(lad[0].keys()))
print('LINE KEYS',list(ln[0].keys()))
for r in ln: print('LINE',r.get('game'),r.get('source'),r.get('home_spread'),r.get('total'),r.get('tip_pt') or r.get('tip_time_pt'),r.get('minutes_to_tip'))
off=collections.defaultdict(list); other=collections.defaultdict(set)
for r in inj:
  if r['source']=='nba_official_pdf' and r.get('status') not in ('AVAILABLE',None): off[r.get('team')].append((r['player'],r['status']))
  elif r.get('status') in ('OUT','DOUBTFUL','QUESTIONABLE','DTD'): other[(r.get('team'),r['player'])].add((r['source'],r['status']))
print('OFFICIAL stamps',sorted(set(r.get('source_stamp') for r in inj if r['source']=='nba_official_pdf')))
for t,v in sorted(off.items(),key=lambda x:str(x[0])): print('OFF',t,sorted(set(v)))
offn={(r.get('team'),r['player']):r['status'] for r in inj if r['source']=='nba_official_pdf'}
for k,v in sorted(other.items(),key=lambda x:str(x)):
  o=offn.get(k)
  if o is None or any(s!=o for _,s in v): print('CONFLICT',k,'official',o,sorted(v))
st=collections.defaultdict(list)
for r in lu:
  if r.get('is_starter'): st[(r['game'],r['team'])].append((r['player'],r.get('starter_status')))
for k,v in sorted(st.items()): print('START',k,sorted(set(v)))
print('games ladder',collections.Counter(r['game'] for r in lad))
