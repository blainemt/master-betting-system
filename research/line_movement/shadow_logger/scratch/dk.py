import json
d=json.load(open('scratch/dk_nhl.json'))
print(d.keys())
for k,v in d.items():
    print(k,type(v).__name__,len(v) if hasattr(v,'__len__') else v)
print(json.dumps(d['events'][0])[:500]); print(json.dumps(d['markets'][0])[:600]); print(json.dumps(d['selections'][0])[:500])
import collections
print(collections.Counter(m['name'] for m in d['markets']).most_common(10))
