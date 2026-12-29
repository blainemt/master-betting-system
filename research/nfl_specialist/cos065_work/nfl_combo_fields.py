import json
from collections import Counter
L=json.load(open('/tmp/cos065_nfl_combo_legs.json'))
G=[x for x in L if x.get('_row_type')=='leg_grades']
c=Counter()
for x in G:
    for k,v in x.items():
        if v is not None: c[k]+=1
print(c.most_common(90))
print(json.dumps(G[0])[:2500])
print(Counter(tuple(sorted((x.get('model_fields_from') or {}).keys())) for x in G).most_common(5))
print(json.dumps(G[0].get('model_fields_from')))
