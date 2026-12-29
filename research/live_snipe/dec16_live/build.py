import json,math,collections
H='/workspace/master-betting/research/live_snipe/dec16_live/'
C=json.load(open(H+'cands.json'))
G={'26DEC16LALMIN','26DEC16SJVGK','26DEC16VANANA','26DEC16NYICOL','26DEC16MEMTEX','26DEC16SOUORE'}
C=[c for c in C if c['g'] in G]
best={}
for c in C:
    k=c['key']; o=best.get(k)
    sc=(c['side']=='no', c['ask'])
    if o is None or sc>((o['side']=='no'),o['ask']): best[k]=c
L=sorted(best.values(),key=lambda c:(c['side']!='no',-c['ask']))
print('pool',len(L),collections.Counter(c['side'] for c in L),'max posted',round(1/math.prod(c['ask'] for c in L),1))
def pref(tgt,L):
    out=[];p=1
    for c in L:
        out.append(c);p*=c['ask']
        if 1/p>=tgt: return out
    return out
# ticket 1000: highest-ask first; ticket 500: start from lower-ask NO legs (different mix, fewer legs)
T1=pref(1000,sorted([c for c in L if c["side"]=="no"],key=lambda c:c["ask"]))
L5=sorted([c for c in L if c['side']=='no'],key=lambda c:c['ask'])
L5=[c for c in L5 if c['ask']>=0.84]
T5=pref(500,L5)
for n,T in (('D16_LIVE_1000',T1),('D16_LIVE_500',T5)):
    print(n,len(T),round(1/math.prod(c['ask'] for c in T),1),collections.Counter(c['g'] for c in T),collections.Counter(c['side'] for c in T))
json.dump(dict(D16_LIVE_1000=T1,D16_LIVE_500=T5),open(H+'tickets.json','w'),indent=1)
print('overlap',len({c['t'] for c in T1}&{c['t'] for c in T5}))
