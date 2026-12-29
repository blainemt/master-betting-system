import json,math,collections,sys
C=json.load(open('cands.json'))
PS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNHLSOG','KXNHLGOAL','KXNHLAST')
EXCL=set(sys.argv[1:])
def pkey(c):
    p=c['t'].split('-'); return (p[1],p[2])
C=[c for c in C if c['g'] not in ('26DEC16MEMTEX','26DEC16SOUORE') or c['g']=='26DEC16SOUORE']
C=[c for c in C if c['g']!='26DEC16MEMTEX' and c['t'] not in EXCL and not (c['ser'].endswith('GAME') and c['side']=='no') and 'PETTERSSON' not in c['t'].upper() and c['bid']>=0.80 and (c['ask']+c['bid'])/2.0>=0.82 and c['ask']-c['bid']<=0.08]
props=[c for c in C if c['ser'] in PS]
games=[c for c in C if c['ser'] not in PS]
byno={};byyes={}
for c in props:
    k=pkey(c)
    if c['side']=='no' and 0.80<=c['ask']<=0.94:
        if k not in byno or abs(c['ask']-0.83)<abs(byno[k]['ask']-0.83): byno[k]=c
    if c['side']=='yes' and 0.80<=c['ask']<=0.94:
        if k not in byyes or c['ask']>byyes[k]['ask']: byyes[k]=c
L=list(byno.values())+[c for k,c in byyes.items() if k not in byno]
# game lines: up to 2 per game+series, same side, NO preferred
byg=collections.defaultdict(list)
for c in games: byg[(c['ser'],c['g'])].append(c)
for k,v in byg.items():
    no=[c for c in v if c['side']=='no' and 0.80<=c['ask']<=0.94]
    ys=[c for c in v if c['side']=='yes' and 0.80<=c['ask']<=0.94]
    pool=no if no else ys
    pool.sort(key=lambda c:-c['ask'])
    L+=pool[:1]
L.sort(key=lambda c:(c['side']!='no',-c['ask']))
tk=json.load(open('tickets.json')); tk['D16_LIVE_HI']=L; json.dump(tk,open('tickets.json','w'),indent=1)
print(len(L),round(1/math.prod(c['ask'] for c in L),1),dict(collections.Counter(c['g'][7:] for c in L)),dict(collections.Counter(c['side'] for c in L)))
for c in L: print(' ',c['g'][7:],c['side'],c['t'],c['title'][:40],c['ask'])
