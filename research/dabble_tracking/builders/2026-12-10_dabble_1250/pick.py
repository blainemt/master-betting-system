import json,math,collections,datetime
import cand as c
R=json.load(open('../y2/rows.json')); idx={(r['league'],r['player'],r['raw_type'],float(r['line']),r['fixture_id']):r for r in R if not r['period']}
def fresh(x):
    r=idx.get((x['league'],x['player'],x['raw_type'],float(x['line']),x['fixture_id']))
    if not r: return None
    s='over' if x['side']=='over' else 'under'
    d=r.get(s+'_price'); return d
bad=[x for x in c.POOL if False]
import sys
excl=set()
while True:
    L=c.solve(0.62,1.0,exclude=excl)
    miss=[]; 
    for x in L:
        d=fresh(x)
        if d is None: miss.append((x['player'],'MISSING')); excl.add(x['player'])
        elif abs(d-x['dabble_decimal'])>1e-9: miss.append((x['player'],x['dabble_decimal'],d))
    print('iter',len(excl),miss)
    # re-evaluate with fresh decimals
    for x in L:
        d=fresh(x)
        if d: 
            m=c.se.leg_multiplier(d)[0]
            if m!=x['m']: print('mult change',x['player'],x['m'],m)
    break
json.dump(L,open('pick_cand.json','w'),default=str)
print(c.summ(L))
