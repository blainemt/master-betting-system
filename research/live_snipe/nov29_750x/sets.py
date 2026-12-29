import json,math
C=json.load(open('pool.json'))
TK={'A':['MIACLE','LALMEM','PHXUTA','ATLNYK'],'B':['MIACLE','BOSSAS','LACGSW','DENTOR'],'C':['BOSSAS','LALMEM','NOPPOR'],
    'D':['ATLNYK','ORLDET','MINSAC'],'E':['DENTOR','NOPPOR','ORLDET','MINSAC']}
def ladder(games):
    best={}
    for c in C:
        if c['game'] not in games: continue
        key=(c['player'],c['ser']) if c['kind']=='prop' else (c['game'],c['ser'])
        if key not in best or c['ask']>best[key]['ask']: best[key]=c
    byg={}
    for c in sorted(best.values(),key=lambda c:-c['ask']): byg.setdefault(c['game'],[]).append(c)
    out=[]
    while any(byg.values()):
        for g in games:
            if byg.get(g): out.append(byg[g].pop(0))
    return out
S={}
for k,games in TK.items():
    L=ladder(games)
    def upto(tg):
        p=1;i=0
        while i<len(L) and 1/p<tg: p*=L[i]['ask']; i+=1
        return L[:i],1/p
    base,pm=upto(1700); rest=[c for c in L if c not in base]
    safe=[];gs=set()
    for c in sorted(rest,key=lambda c:-c['ask']):
        if c['ask']>=0.90 and c['game'] not in gs: safe.append(c); gs.add(c['game'])
    S[k+'0_base1700']=base
    for j in range(1,min(3,len(safe))+1): S[f'{k}{j}_base+{j}safe']=base+safe[:j]
    for tg in (1400,2200,2700):
        b2,_=upto(tg); S[f'{k}_base{tg}']=b2
    print(k,len(L),'base legs',len(base),'posted',round(pm),'safe adds',[ (c['player'],c['ask']) for c in safe[:3]], 'b2200 legs',len(b2))
json.dump({k:[(c['t'],c['side']) for c in v] for k,v in S.items()},open('sets.json','w'))
