import json
from collections import Counter, defaultdict
L=json.load(open('/tmp/cos065_nfl_combo_legs.json'))
print(Counter((x.get('_row_type'), x.get('outcome') is not None, x.get('result') not in (None,'')) for x in L))
print('is_corr',Counter(x.get('_is_corr') for x in L),'paper',Counter(x.get('_paper') for x in L))
# placement rows outcome?
pl=[x for x in L if x.get('_row_type') is None]
print('placement outcome',Counter(str(x.get('outcome')) for x in pl),'result',Counter(str(x.get('result')) for x in pl))
def tk(x): return x.get('market_ticker') or x.get('ticker')
print('sample placement later', json.dumps(pl[len(pl)//2])[:1500])
for x in pl:
    if x.get('outcome'): print(json.dumps(x)[:1200]); break
