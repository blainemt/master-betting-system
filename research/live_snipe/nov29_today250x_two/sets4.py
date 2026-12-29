import json,math
C=json.load(open('pool.json'))
L=[c for c in C if c['model_p']>=0.65 and c['ask']<=c['model_p']+0.10 and c['ask']>=0.6]
g={}
for c in L: g.setdefault((c['player'],c['ser']),[]).append(c)
for v in g.values(): v.sort(key=lambda c:-c['ask'])
keys=sorted(g,key=lambda k:-g[k][0]['ask'])
def pm(s): return 1/math.prod(c['ask'] for c in s)
soft={k:g[k][0] for k in keys}
hard={k:(g[k][1] if len(g[k])>1 else g[k][0]) for k in keys}
# B1: softest lines, drop weakest groups until posted near target
def trim(pick,tg,n_min=40,skip=()):
    s=[pick[k] for k in keys if k not in skip]
    s.sort(key=lambda c:-c['ask'])
    while len(s)>n_min and pm(s[:-1])>=tg: s=s[:-1]
    return s
S={}
for tg in (500,650,800): S[f'B1_soft_{tg}']=trim(soft,tg)
# B2: harder line in multi groups, and drop the groups whose softest line B1 kept weakest-first differently
for tg in (500,650,800): S[f'B2_hard_{tg}']=trim(hard,tg)
for k,s in S.items(): print(k,len(s),round(pm(s)),'min',min(c['ask'] for c in s),'m80',sum(c['model_p']>=0.8 for c in s),{gm:sum(c['game']==gm for c in s) for gm in ('MINSAC','LACGSW','LVCLE')},'exist',sum(c['exist'] for c in s))
a={c['t'] for c in S['B1_soft_650']}; b={c['t'] for c in S['B2_hard_650']}; print('overlap 650',len(a&b))
json.dump({k:[c['t'] for c in v] for k,v in S.items()},open('sets.json','w'))
mix={k:(g[k][1] if len(g[k])>1 and g[k][1]['ask']>=0.75 else g[k][0]) for k in keys}
S2={'B1_soft_635':S['B1_soft_500'],'B1_soft_947':S['B1_soft_650'],'B2_hard_1040':S['B2_hard_500']}
for tg in (450,600): S2[f'B2_mix_{tg}']=trim(mix,tg)
for k,s in S2.items(): print(k,len(s),round(pm(s)),'ov B1_635',len({c['t'] for c in s}&{c['t'] for c in S['B1_soft_500']}))
json.dump({k:[c['t'] for c in v] for k,v in S2.items()},open('sets.json','w'))
