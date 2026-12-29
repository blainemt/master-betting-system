import json, os
from collections import Counter
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
def legs_of(d):
    L=d.get('legs')
    if isinstance(L,list): return L
    lf=d.get('legs_file')
    if lf and os.path.exists(lf):
        try:
            x=json.load(open(lf))
            if isinstance(x,dict): x=x.get('legs') or []
            return x if isinstance(x,list) else []
        except Exception: return []
    return []
out=[]; miss=0
for i,d in enumerate(rows):
    if d.get('legs_file') and not os.path.exists(d['legs_file']): miss+=1
    for l in legs_of(d):
        if not isinstance(l,dict): continue
        t=str(l.get('market_ticker') or l.get('ticker') or '')
        s=str(l.get('sport') or '').lower()
        if s=='nfl' or t.upper().startswith('KXNFL'):
            rec=dict(l); rec['_row']=i; rec['_row_type']=d.get('row_type'); rec['_placed']=d.get('placed_at') or d.get('ts_pt'); rec['_paper']=d.get('paper'); rec['_is_corr']=d.get('is_correction'); rec['_slate']=d.get('slate_date')
            out.append(rec)
print('missing legs_file',miss,'nfl legs raw',len(out))
json.dump(out,open('/tmp/cos065_nfl_combo_legs.json','w'),default=str)
for f in ['result','outcome','side','series','market_status']:
    print(f,Counter(str(x.get(f)) for x in out).most_common(15))
print(Counter(str(x.get('_row_type')) for x in out))
print(Counter(str(x.get('market_ticker') or x.get('ticker')).split('-')[0] for x in out))
import random
for x in out[:2]+out[-2:]: print(json.dumps(x)[:1800])
