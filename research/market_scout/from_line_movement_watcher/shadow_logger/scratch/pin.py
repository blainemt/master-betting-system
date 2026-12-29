import json,collections
m=json.load(open('scratch/pin_nhl_m.json')); k=json.load(open('scratch/pin_nhl_mk.json'))
print(len(m),len(k))
c=collections.Counter((x['type'],bool(x.get('parentId'))) for x in m); print(c)
x=[x for x in m if x['type']=='matchup' and not x.get('parentId')][0]; print(json.dumps(x)[:900])
sp=[x for x in m if x['type']=='special'][:2]; print(json.dumps(sp)[:1500])
print(collections.Counter(x['type'] for x in k), collections.Counter(x['key'].split(';')[2] if x['key'].count(';')>1 else x['key'] for x in k).most_common(8))
print(json.dumps(k[0])[:500])
ids={x['id'] for x in sp}; kp=[y for y in k if y['matchupId'] in {s['id'] for s in m if s['type']=='special'}][:2]; print(json.dumps(kp)[:900])
