import json,math,collections
C=json.load(open('cands.json'))
PS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNHLSOG','KXNHLGOAL','KXNHLAST')
def key(c):
    p=c['t'].split('-')
    return ('P',p[1],p[2]) if c['ser'] in PS else ('F',c['ser'],c['g'])
C=[c for c in C if c['g']!='26DEC16MEMTEX' and not (c['ser'].endswith('GAME') and c['side']=='no') and 'PETTERSSON' not in c['t'].upper() and c['bid']>0 and c['ask']-c['bid']<=0.08]
byno={};byyes={}
for c in C:
    k=key(c)
    if c['side']=='no' and 0.68<=c['ask']<=0.92:
        if k not in byno or abs(c['ask']-0.82)<abs(byno[k]['ask']-0.82): byno[k]=c
    if c['side']=='yes' and 0.74<=c['ask']<=0.90:
        if k not in byyes or c['ask']>byyes[k]['ask']: byyes[k]=c
L=list(byno.values())+[c for k,c in byyes.items() if k not in byno]
tk=json.load(open('tickets.json')); tk['D16_LIVE_HI']=L; json.dump(tk,open('tickets.json','w'),indent=1)
print(len(L),round(1/math.prod(c['ask'] for c in L),1))
