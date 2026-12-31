import json, collections
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if '"combo_fill"' in l]
rows=[r for r in rows if r.get('event')=='combo_fill' and str(r.get('slate_date') or r.get('ts_pt') or '').startswith('2026-12-30')]
print('fills',len(rows))
seen={}
for r in rows:
    for l in r.get('legs') or []:
        k=(l.get('ticker') or l.get('market_ticker'), l.get('side'))
        seen.setdefault(k,l)
print('distinct legs',len(seen))
c=collections.Counter(); ex=[]
keys=collections.Counter()
for k,l in seen.items():
    for kk in l: keys[kk]+=1
    mp=l.get('model_p'); ask=l.get('side_ask'); mg=l.get('model_gate') or {}
    below = mp is not None and ask is not None and mp < ask
    c[(l.get('prob_source'), below, bool(mg))]+=1
    if below and len(ex)<6: ex.append({x:l.get(x) for x in ('ticker','side','side_ask','model_p','sharp_p','best_p','rank_p','prob_source','model_source','model_gate','cal_source','raw_model_p','recal_p')})
for kk,v in sorted(c.items(), key=str): print(kk,v)
print([k for k in keys if 'p' in k.lower() and ('prob' in k or k.endswith('_p') or 'gate' in k)])
for e in ex: print(json.dumps(e))
