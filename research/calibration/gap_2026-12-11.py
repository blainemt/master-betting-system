# Dec 10 placed legs: hit vs ask split by model_p - side_ask, and by player (read-only).
import json,collections
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
lg={}
for r in rows:
    if r.get('row_type')=='leg_grades': lg[r['ticker']]=r
D={}; tick=collections.defaultdict(set)
for t,r in lg.items():
    if not str(r.get('ref_id','')).startswith('dec10_'): continue
    for L in r['legs']:
        if L['outcome'] in('hit','miss'): D[(L['market_ticker'],L['side'])]=L; tick[(L['market_ticker'],L['side'])].add(r['tag'])
print('distinct Dec10 legs',len(D))
for lo,hi in ((-1,-0.02),(-0.02,0),(0,0.02),(0.02,1)):
    v=[L for L in D.values() if L.get('model_p') is not None and lo<=L['model_p']-L['side_ask']<hi]
    if v: print(f'gap [{lo},{hi}) n {len(v)} hit {100*sum(L["outcome"]=="hit" for L in v)/len(v):.1f} ask {100*sum(L["side_ask"] for L in v)/len(v):.1f} model {100*sum(L["model_p"] for L in v)/len(v):.1f}')
for name,f in (('REB yes line<=2',lambda L:L['series']=='KXNBAREB' and L['side']=='yes' and int(L['market_ticker'].rsplit('-',1)[1])<=2),('REB yes line>2',lambda L:L['series']=='KXNBAREB' and L['side']=='yes' and int(L['market_ticker'].rsplit('-',1)[1])>2),('PTS no line>=20',lambda L:L['series']=='KXNBAPTS' and L['side']=='no' and int(L['market_ticker'].rsplit('-',1)[1])>=20),('PTS no line<20',lambda L:L['series']=='KXNBAPTS' and L['side']=='no' and int(L['market_ticker'].rsplit('-',1)[1])<20)):
    v=[L for L in D.values() if f(L)]
    if v: print(name,'n',len(v),'hit %.1f ask %.1f'%(100*sum(L['outcome']=='hit' for L in v)/len(v),100*sum(L['side_ask'] for L in v)/len(v)))
legs_per=collections.Counter(len(s) for s in tick.values()); print('tickets per distinct leg',sorted(legs_per.items()))
# joint at ask per ticket
for t,r in lg.items():
    if not str(r.get('ref_id','')).startswith('dec10_'): continue
    p=1;pm=1
    for L in r['legs']:
        if L.get('side_ask'): p*=L['side_ask']
        if L.get('model_p'): pm*=L['model_p']
    print(r['tag'],'legs',r['n_legs'],'prod ask %.4f prod model %.4f'%(p,pm))
