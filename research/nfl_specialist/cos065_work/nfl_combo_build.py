import json, re
from collections import Counter, defaultdict
L=json.load(open('/tmp/cos065_nfl_combo_legs.json'))
G=[x for x in L if x.get('_row_type')=='leg_grades']
def tk(x): return x.get('market_ticker') or x.get('ticker')
# map placement info
P={}
for x in L:
    if x.get('_row_type') is None:
        k=(tk(x), str(x.get('side')).lower())
        P.setdefault(k,x)
rows=json.loads('[]')
keys=Counter((tk(x),str(x.get('side')).lower()) for x in G)
print('graded legs',len(G),'unique ticker+side',len(keys))
print('outcome',Counter(x['outcome'] for x in G))
print('corr rows',Counter(x.get('_is_corr') for x in G))
# conflicting outcomes for same ticker+side
by=defaultdict(set)
for x in G: by[(tk(x),str(x.get('side')).lower())].add(x['outcome'])
print('conflicting',sum(1 for v in by.values() if len(v)>1))
# placement match
m=sum(1 for k in keys if k in P); print('graded keys with placement record',m, 'placement keys',len(P))
print('placement keys', Counter(tuple(sorted(set(x)-{'_row'}))[:0] for x in P.values()))
pk=Counter()
for x in P.values():
    for k in x: pk[k]+=1
print(pk.most_common(80))
