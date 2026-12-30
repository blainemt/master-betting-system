import sys,json,collections,math
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from execpm import *
for maxg in [5,12,20]:
 sel=add_to([],C['legs'],1e9,collections.Counter(),seed=1,maxlegs=200)
 print(maxg,stats(sel),collections.Counter(l['game'] for l in sel))
 break
print('players',len({(l['game'],l['player']) for l in C['legs'] if l.get('player')}))
# inspect excluded liquidity
by=collections.defaultdict(list)
for l in C['legs']:by[l['game']].append(l)
mapping=json.load(open(D+'mapping.json'))
cnt=collections.Counter()
for s,ms in json.load(open(D+'pool_markets.json')).items():
 for m in ms:
  sp=sport(s);g=sp+':'+m['event_ticker'].split('-')[1]
  gm=mapping.get(g)
  if not gm or gm['start']<='2026-12-30T00:30':continue
  for side in ['yes','no']:
   try:ask=float(m[side+'_ask_dollars']);bid=float(m[side+'_bid_dollars'])
   except:continue
   if .9<=ask<.99:
    cnt[(s,'90-98','tight' if ask-bid<=.0401 and bid>=.88 else 'wide' if ask-bid<=.08 else 'very wide')]+=1
for k,v in sorted(cnt.items()):print(k,v)
