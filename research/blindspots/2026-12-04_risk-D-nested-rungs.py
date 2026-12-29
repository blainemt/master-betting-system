
import json,re,random
from collections import defaultdict
d=json.load(open('/workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json'))
legs={}
for t in d:
  for l in t['legs']:
    if l.get('status')!='finalized' or l.get('ask') is None or l['result'] not in('yes','no'): continue
    ev=l['event']; ser=ev.split('-')[0]; gk=(ser[:6], ev.split('-')[1]) if '-' in ev else None
    if gk is None: continue
    legs[(l['leg'],l['side'])]=dict(leg=l['leg'],side=l['side'],ask=l['ask'],miss=int(l['result']!=l['side']),ev=ev,game=ev.split('-')[1])
def grp(l):  # market group = ticker without rung
  p=l['leg'].split('-')
  return '-'.join(p[:-1]) if len(p)>=3 else l['leg']
def player(l):
  p=l['leg'].split('-')
  if len(p)>=4: return (l['game'], re.sub(r'\d+$','',p[2]))
  return (l['game'],grp(l))
def D(L):
  G=defaultdict(list)
  for l in L: G[l['game']].append(l)
  G={k:v for k,v in G.items() if len(v)>=2}
  allL=[l for v in G.values() for l in v]
  q=[1-l['ask'] for l in allL]; obs=sum(l['miss'] for l in allL)/len(allL); sh=obs-sum(q)/len(q)
  num=den=0
  for v in G.values():
    ps=[min(.999,max(.001,1-l['ask']+sh)) for l in v]; m=sum(l['miss'] for l in v)
    num+=(m-sum(ps))**2; den+=sum(p*(1-p) for p in ps)
  return round(num/den,4),len(G),len(allL)
L=list(legs.values())
print('all unique leg/side', D(L))
def dedupe(L,key,seed):
  r=random.Random(seed); B=defaultdict(list)
  for l in L: B[key(l)].append(l)
  return [r.choice(v) for v in B.values()]
for name,key in [('one per market group',lambda l:(l['game'],grp(l))),('one per player/market-entity',player)]:
  vals=[D(dedupe(L,key,s)) for s in range(20)]
  ds=sorted(v[0] for v in vals); print(name,'D median',ds[10],'range',ds[0],ds[-1],'games/legs',vals[0][1],vals[0][2])
# how many games have nested rungs
B=defaultdict(int)
for l in L: B[(l['game'],grp(l))]+=1
print('market groups',len(B),'with >=2 rungs',sum(1 for v in B.values() if v>=2),'legs in multi-rung groups',sum(v for v in B.values() if v>=2))
# sport D for one-per-player
