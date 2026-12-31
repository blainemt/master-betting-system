#!/usr/bin/env python3
"""QA-2026-12-30-0757: D30 AM leg overlap, model_p vs ask, and D29 per-game shared-miss concentration (read-only)."""
import json, collections
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
f=[r for r in rows if r.get('event')=='combo_fill' and r.get('slate_date')=='2026-12-30']
sets={}
for r in f:
    legs=r['legs']; t=r['tag']
    s=frozenset((g.get('market_ticker'),g.get('side')) for g in legs); sets[t]=s
    below=sum(1 for g in legs if g.get('model_p') is not None and g.get('side_ask') is not None and g['model_p']<g['side_ask'])
    asks=[g.get('side_ask') for g in legs]
    sports=collections.Counter(g.get('sport') for g in legs)
    print(t,'legs',len(legs),'model_p<ask',below,'ask range',min(a for a in asks if a),max(a for a in asks if a),dict(sports),'fill_mult',r.get('filled_mult'),'target',r.get('target_multiple'),'floor',r.get('prob_floor_used'))
ts=list(sets)
for i in range(len(ts)):
    for j in range(i+1,len(ts)):
        a,b=sets[ts[i]],sets[ts[j]]
        if a&b: print('overlap',ts[i],ts[j],len(a&b),'of',len(a),len(b),'identical' if a==b else '')
# leg appearance count across D30 tickets
c=collections.Counter(x for s in sets.values() for x in s)
print('legs on >=3 D30 tickets:',sum(1 for v in c.values() if v>=3),'max',max(c.values()))
print('D30 leg sample:', json.dumps({k:f[0]['legs'][0].get(k) for k in ['market_title','sport','side','side_ask','model_p','cal_p','model_market','leg_type']})[:400])
