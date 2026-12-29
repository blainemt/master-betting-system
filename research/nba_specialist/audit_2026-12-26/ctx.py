#!/usr/bin/env python3
import json, collections, csv
FL='/workspace/master-betting/research/nba_specialist/forward_logger/logs/2026-12-26/'
ld=lambda f:[json.loads(x) for x in open(FL+f)]
inj=ld('injuries.jsonl'); lu=ld('lineups.jsonl'); ln=ld('lines.jsonl'); lad=ld('ladder.jsonl')
print('inj keys', list(inj[0].keys()))
print('line rows'); [print({k:r.get(k) for k in ['game','source','home_spread','total','minutes_to_tip','tip_pt','commence_pt']}) for r in ln]
off=[r for r in inj if r['source']=='nba_official_pdf']
print('official stamp', set(r.get('source_stamp') for r in off))
byteam=collections.defaultdict(list)
for r in inj:
  byteam[(r.get('team'),r['player'])].append((r['source'],r['status']))
for (t,p),v in sorted(byteam.items(), key=lambda x:(str(x[0][0]),x[0][1])):
  st=dict(v)
  if any(s in ('OUT','DOUBTFUL','QUESTIONABLE','DTD','PROBABLE') for s in st.values()):
    print(t,p,st)
st=collections.defaultdict(list)
for r in lu:
  if r['is_starter']: st[(r['game'],r['team'])].append((r['player'],r['starter_status']))
for k,v in sorted(st.items()): print('START',k,v)
print('games ladder', collections.Counter(r['game'] for r in lad))
print('lad keys', list(lad[0].keys()))
