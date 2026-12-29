import json,math,collections
H='/workspace/master-betting/research/live_snipe/dec16_live/'
C=json.load(open(H+'cands.json'))
G={'26DEC16LALMIN','26DEC16SJVGK','26DEC16VANANA','26DEC16NYICOL','26DEC16MEMTEX','26DEC16SOUORE'}
C=[c for c in C if c['g'] in G and not (c['ser'].endswith('GAME') and c['side']=='no') and 'PETTERSSON' not in c['t'].upper()]
PS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNHLSOG','KXNHLGOAL','KXNHLAST')
def key(c):
    p=c['t'].split('-')
    return ('P',p[1],p[2]) if c['ser'] in PS else ('F',c['ser'],c['g'])
# one leg per player / per game-family; prefer NO, ask closest to 0.76
best={}
for c in C:
    k=key(c); sc=(c['side']=='no', -abs(c['ask']-0.76))
    o=best.get(k)
    if o is None or sc>((o['side']=='no'),-abs(o['ask']-0.76)): best[k]=c
L=[c for c in best.values() if 0.68<=c['ask']<=0.86]
L.sort(key=lambda c:(c['side']!='no',abs(c['ask']-0.76)))
def pref(tgt,L):
    out=[];p=1
    for c in L:
        out.append(c);p*=c['ask']
        if 1/p>=tgt: return out
    return out
# spread across games: round-robin by game
byg=collections.defaultdict(list)
for c in L: byg[c['g']].append(c)
RR=[]; 
while any(byg.values()):
    for g in list(byg):
        if byg[g]: RR.append(byg[g].pop(0))
T1=pref(1500,RR); T5=pref(700,RR[1:])
print('pool',len(L))
for n,T in (('D16_LIVE_1000',T1),('D16_LIVE_500',T5)):
    print(n,len(T),round(1/math.prod(c['ask'] for c in T),1),dict(collections.Counter(c['g'] for c in T)),dict(collections.Counter(c['side'] for c in T)))
json.dump(dict(D16_LIVE_1000=T1,D16_LIVE_500=T5),open(H+'tickets.json','w'),indent=1)
