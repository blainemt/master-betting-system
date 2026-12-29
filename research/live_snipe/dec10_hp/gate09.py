"""Dec 10 copy of the Dec 9 executor gates (+ CBB alt-spread NO non-raw-edge rule) over fw_pool.json -> fw_pool_g.json: src=model, ask in [0.85,0.95), p (anchored raw) > ask, p <= ask+0.05, no CBB totals YES/overs,
one safest rung per game line (highest p, ties higher ask), <=2 legs per game (one per game line). Prints chosen legs."""
import json,collections,sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import guards
d=json.load(open('fw_pool.json')); G=collections.defaultdict(list); drops=collections.Counter()
for c in d['legs']:
    if c['src']!='model': drops['not model']+=1; continue
    if not (0.85<=c['ask']<0.95): drops['ask band']+=1; continue
    if c['pre'] is None or c['pre']<=c['ask']: drops['p<=ask']+=1; continue
    if c['pre']>c['ask']+0.05: drops['gap veto']+=1; continue
    if c['lg']=='cbb' and c['total'] and (c['side']=='yes' or not c.get('under')): drops['cbb total yes/over']+=1; continue
    if guards.cbb_spread_no_edge_required() and guards.is_cbb_spread_no(c) and not guards.cbb_spread_no_edge(c)[0]: drops['cbb alt-spread NO no non-raw edge']+=1; continue   # Dec 10 rule
    G[tuple(c['lad'])].append(c)
keep=[max(v,key=lambda c:(c['pre'],c['ask'])) for v in G.values()]
pg=collections.Counter(); out=[]
for c in sorted(keep,key=lambda c:c['ask']):
    if pg[c['game']]>=2: continue
    pg[c['game']]+=1; out.append(c)
d['legs']=out; d['gated_by']='gate09.py (Dec 9 executor gates); provenance empty allowlist, RAW_P_CAL_NOT_CALIBRATED only'
json.dump(d,open('fw_pool_g.json','w'),indent=0)
print('gate drops',dict(drops),'kept',len(out))
for c in out: print(' ',c['game'],c['t'],c['side'],c['ask'],round(c['pre'],4))
