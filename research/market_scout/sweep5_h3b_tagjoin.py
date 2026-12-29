
import json,collections,statistics as st
from datetime import datetime
rows=[json.loads(l) for l in open('/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl') if l.strip()]
def ts(r):
  try: return datetime.fromisoformat(str(r.get('ts_pt') or r.get('ts_rfq'))).timestamp()
  except: return None
def ask(l):
  for k in ('live_ask','ask','yes_ask'):
    v=l.get(k)
    if isinstance(v,(int,float)) and v>0: return float(v)
builds={}
J=[]
for i,r in enumerate(rows):
  L=[l for l in (r.get('legs') or []) if isinstance(l,dict) and l.get('ticker')]
  if L and r.get('rfq'): builds[r['rfq']]=(ts(r),L)
  q=r.get('quoted_mult')
  if isinstance(q,(int,float)) and q>0 and r.get('tag') and r.get('rfq'):
    b=builds.get(r['rfq'])
    if b and ts(r) and 0<=ts(r)-b[0]<=900: J.append(dict(i=i,src=r.get('source'),tag=r['tag'],ts=ts(r),tsp=str(r.get('ts_pt') or r.get('ts_rfq')),q=q,legs=b[1],pp=r.get('pct_of_posted')))
print('joined quote rows',len(J),collections.Counter(j['src'] for j in J))
# best quote per (src,tag,build) — use the max quoted_mult in the round (best maker offer) 
best={}
for j in J:
  k=(j['src'],j['tag'],frozenset(l['ticker'] for l in j['legs']))
  if k not in best or j['q']>best[k]['q']: best[k]=j
B=list(best.values())
pairs=[]
for v in B:
  V=frozenset(l['ticker'] for l in v['legs']); cand=None
  for b in B:
    if b is v or b['src']!=v['src']: continue
    S=frozenset(l['ticker'] for l in b['legs'])
    if S<V and 1<=len(V-S)<=5 and abs(b['ts']-v['ts'])<=900:
      if cand is None or len(S)>cand[0]: cand=(len(S),b,S)
  if not cand: continue
  _,b,S=cand
  added=[l for l in v['legs'] if l['ticker'] not in S]; asks=[ask(l) for l in added]
  if None in asks: continue
  fair=1
  for x in asks: fair/=x
  pairs.append(dict(src=v['src'],base=b['tag'],var=v['tag'],tsp=v['tsp'],qB=b['q'],qV=v['q'],ratio=v['q']/b['q'],fair=fair,m=v['q']/b['q']/fair-1,asks=asks,mk=[l.get('market') for l in added]))
for p in pairs: print(p['tsp'][:16],p['src'],p['base'],'->',p['var'],'qB',p['qB'],'qV',p['qV'],'ratio',round(p['ratio'],3),'fair',round(p['fair'],3),'m',round(p['m'],3),p['asks'],p['mk'])
print('n',len(pairs),'chalk>=.90',sum(min(p['asks'])>=.9 for p in pairs))
json.dump(pairs,open('/workspace/scratch/market_scout_2026-12-01/sweep5/h3b_pairs_dec01_tagjoin.json','w'))
