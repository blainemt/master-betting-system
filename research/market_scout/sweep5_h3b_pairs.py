
import json,collections,random,statistics as st
from datetime import datetime
rows=[json.loads(l) for l in open('/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl') if l.strip()]
def legs(r): return [l for l in (r.get('legs') or []) if isinstance(l,dict) and l.get('ticker')]
def tick(r): return frozenset(l['ticker'] for l in legs(r))
def ts(r):
  try: return datetime.fromisoformat(str(r.get('ts_pt') or r.get('ts_rfq'))).timestamp()
  except: return None
def ask(l):
  for k in ('live_ask','ask','yes_ask'):
    v=l.get(k)
    if isinstance(v,(int,float)) and v>0: return float(v)
  return None
def mp(l):
  for k in ('cal_use','cal_p','model_p'):
    v=l.get(k)
    if isinstance(v,(int,float)) and v>0: return float(v)
  return None
C=[(i,r) for i,r in enumerate(rows) if isinstance(r.get('quoted_mult'),(int,float)) and r['quoted_mult']>0 and tick(r) and ts(r) and r.get('source')]
pairs=[]
for b,rv in C:
  V=tick(rv); best=None
  for a,rb in C:
    if a==b or rb.get('source')!=rv.get('source'): continue
    B=tick(rb)
    if B<V and 1<=len(V-B)<=5 and abs(ts(rb)-ts(rv))<=900:
      key=(len(B),-abs(ts(rb)-ts(rv)))
      if best is None or key>best[0]: best=(key,a,rb)
  if not best: continue
  _,a,rb=best
  added=[l for l in legs(rv) if l['ticker'] not in tick(rb)]
  asks=[ask(l) for l in added]
  if any(x is None for x in asks): continue
  fair=1.0
  for x in asks: fair/=x
  ratio=rv['quoted_mult']/rb['quoted_mult']
  mps=[mp(l) for l in added]
  fm=None
  if all(mps): 
    fm=1.0
    for x in mps: fm/=x
  pairs.append(dict(vi=b,bi=a,src=rv['source'],ts=ts(rv),tsp=rv.get('ts_pt'),nB=len(tick(rb)),nadd=len(added),asks=asks,minask=min(asks),qB=rb['quoted_mult'],qV=rv['quoted_mult'],ratio=ratio,fair=fair,m=ratio/fair-1,mmodel=(ratio/fm-1) if fm else None,
    dpp=(rv.get('pct_of_posted')-rb.get('pct_of_posted')) if isinstance(rv.get('pct_of_posted'),(int,float)) and isinstance(rb.get('pct_of_posted'),(int,float)) else None,
    added=[(l['ticker'],l.get('market'),ask(l)) for l in added]))
# explicit sets rows 0-1
print('sets rows:',[list(rows[i]['sets'][0].keys()) if isinstance(rows[i]['sets'],list) else list(rows[i]['sets'].keys())[:5] for i in (0,1)])
def summarize(P,label):
  if not P: print(label,'n=0');return
  ms=[p['m'] for p in P]
  cl=collections.defaultdict(list)
  for p in P: cl[(p['src'],int(p['ts']//900))].append(p['m'])
  keys=list(cl); random.seed(20261201); bs=[]
  for _ in range(2000):
    s=[x for k in random.choices(keys,k=len(keys)) for x in cl[k]]
    bs.append(sum(s)/len(s))
  bs.sort()
  P2=sorted(P,key=lambda p:p['ts']); h=len(P2)//2
  h1=st.mean(p['m'] for p in P2[:h]) if h else None; h2=st.mean(p['m'] for p in P2[h:])
  print(f"{label}: n={len(P)} clusters={len(keys)} mean m={st.mean(ms):+.3f} median={st.median(ms):+.3f} CI95=[{bs[50]:+.3f},{bs[1949]:+.3f}] halves={h1 and round(h1,3)},{round(h2,3)} frac>0={sum(x>0 for x in ms)/len(ms):.2f}")
  mm=[p['mmodel'] for p in P if p['mmodel'] is not None]
  if mm: print('   model-p diag mean',round(st.mean(mm),3),'n',len(mm))
  dd=[p['dpp'] for p in P if p['dpp'] is not None]
  if dd: print('   d pct_of_posted mean',round(st.mean(dd),4),'n',len(dd))
prim=[p for p in pairs if p['minask']>=0.90]
summarize(prim,'PRIMARY added asks>=0.90')
summarize(pairs,'SECONDARY any added')
print('sources primary',collections.Counter(p['src'] for p in prim))
print('sources all',collections.Counter(p['src'] for p in pairs))
for p in sorted(prim,key=lambda p:p['ts'])[:60]:
  print(p['tsp'][:16],p['src'][:22],p['nB'],'+',p['nadd'],'qB',round(p['qB'],2),'qV',round(p['qV'],2),'ratio',round(p['ratio'],3),'fair',round(p['fair'],3),'m',round(p['m'],3),[ (t.split('-')[0],a) for t,_,a in p['added']])
json.dump(pairs,open('/workspace/scratch/market_scout_2026-12-01/sweep5/h3b_pairs.json','w'),default=str)
