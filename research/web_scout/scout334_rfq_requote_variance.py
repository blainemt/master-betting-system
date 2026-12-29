# scout334: SCH-P03 first test - RFQ quote variance on re-requests of the same Kalshi combo (read-only)
import json,collections,math,statistics as st
rows=[]
def walk(x,src,ts):
  if isinstance(x,dict):
    if x.get('mve') and (x.get('best_yes_price') or x.get('best_yes')):
      rows.append(dict(ts=str(x.get('ts_rfq') or x.get('ts_pt') or ts),mve=x['mve'],pm=x.get('posted_mult'),by=x.get('best_yes_price') or x.get('best_yes'),nq=x.get('n_quotes')))
    for v in x.values(): walk(v,src,x.get('ts_pt') or ts)
  elif isinstance(x,list):
    for v in x: walk(v,src,ts)
for l in open('research/bankroll_scaling/safe_leg_requote_log.jsonl'):
  try:x=json.loads(l)
  except:continue
  walk(x,x.get('source'),x.get('ts_pt'))
seen=set();u=[]
for r in rows:
  if not (r['by'] and r['pm']): continue
  k=(r['mve'],r['ts'][:19])
  if k in seen: continue
  seen.add(k);u.append(r)
bym=collections.defaultdict(list)
for r in u: bym[r['mve']].append(r)
rep={m:sorted(v,key=lambda r:r['ts']) for m,v in bym.items() if len(v)>1}
lr=[math.log(max(r['by'] for r in v)/min(r['by'] for r in v)) for v in rep.values()]
g=[math.log(v[0]['by']/min(r['by'] for r in v)) for v in rep.values()]
dl=[math.log(v[-1]['by']/v[0]['by']) for v in rep.values()]
pairs=sum(len(v)-1 for v in rep.values()); chg=sum(abs(a['by']-b['by'])>1e-6 for v in rep.values() for a,b in zip(v,v[1:]))
print('unique quotes',len(u),'repeated combos',len(rep),'requote pairs',pairs,'changed',chg)
print('log max/min median %.3f mean %.3f max %.3f'%(st.median(lr),st.mean(lr),max(lr)))
print('best-of-N saving vs first, mean log %.3f; share first already best %.2f'%(st.mean(g),sum(x<1e-9 for x in g)/len(g)))
print('last vs first mean log %.3f; cheaper later %d, pricier later %d'%(st.mean(dl),sum(x<-1e-9 for x in dl),sum(x>1e-9 for x in dl)))
