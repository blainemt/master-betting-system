import json, os
from collections import Counter
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
sp=Counter(); lk=Counter(); ex=[]
nfl_legs=0
def legs_of(d):
    L=d.get('legs')
    if isinstance(L,list): return L
    lf=d.get('legs_file')
    if lf and os.path.exists(lf):
        try:
            x=json.load(open(lf))
            if isinstance(x,dict): x=x.get('legs') or x.get('markets') or []
            return x if isinstance(x,list) else []
        except Exception as e: return []
    return []
cnt=Counter()
for d in rows:
    L=legs_of(d)
    cnt['with_legs' if L else 'no_legs']+=1
    for l in L:
        if not isinstance(l,dict): continue
        for k in l: lk[k]+=1
        s=l.get('sport') or l.get('league') or (l.get('ticker') or l.get('market_ticker') or '')
        sp[str(s)[:12] if l.get('sport') or l.get('league') else str(s).split('-')[0]]+=1
print(cnt); print(lk.most_common(60)); print(sp.most_common(40))
