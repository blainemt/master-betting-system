import json,math,collections
import cand as c
L=json.load(open('pick_cand.json')); K=lambda x:(x['player'],x['raw_type'],x['line'],x['side'])
inS={x['player'] for x in L}
for x in sorted(L,key=lambda x:(x['league']!='nhl',x['start_ts'],x['short'])): print(f"{x['p_est']:.4f} m={x['m']} {x['league']} {x['short']} {x['start_pt']} {x['player']} {x['team']} {x['raw_type']} {x['line']} {x['side']} model={x['model_p']} nv={x['novig']} dec={x['dabble_decimal']} flag10={x['flag10']} conf={x['mc']} inj={x['injury']}")
# backups: single swaps keeping constraints, floor .62, est>=1.0
def valid(S):
    if len(S)!=16: return False
    if len({x['player'] for x in S})<16: return False
    cnt=collections.Counter((x['team'],x['stat']) for x in S)
    if max(cnt.values())>1: return False
    g=collections.Counter(x['game'] for x in S if x['league']=='nba' and x['side']=='under')
    if g and max(g.values())>2: return False
    return c.se.estimate_slip([x['m'] for x in S])['estimate']>=1.0
res=[]
for b in c.POOL:
    if b['player'] in inS or b['p_est']<0.62: continue
    for r in L:
        S=[x for x in L if x is not r]+[b]
        if valid(S): res.append((b,r,math.prod(x['p_est'] for x in S)))
best={}
for b,r,j in res:
    k=b['player']
    if k not in best or j>best[k][2]: best[k]=(b,r,j)
for b,r,j in sorted(best.values(),key=lambda t:-t[2])[:15]: print('BK',b['p_est'],b['m'],b['league'],b['short'],b['player'],b['raw_type'],b['line'],b['side'],'->',r['player'],round(j,6),b['model_p'],b['novig'],b['flag10'])
