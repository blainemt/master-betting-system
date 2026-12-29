import json,math
C=json.load(open('pool.json'))
TK={'A':['MIACLE','LALMEM','PHXUTA','ATLNYK'],'B':['MIACLE','BOSSAS','LACGSW','DENTOR'],'C':['BOSSAS','LALMEM','NOPPOR'],
    'D':['ATLNYK','ORLDET','MINSAC'],'E':['DENTOR','NOPPOR','ORLDET','MINSAC']}
def ladder(games,lo,hi,center,props_only=True):
    best={}
    for c in C:
        if c['game'] not in games or not(lo<=c['ask']<=hi): continue
        if props_only and c['kind']!='prop': continue
        key=c['player'] if c['kind']=='prop' else (c['game'],c['ser'])
        if key not in best or abs(c['ask']-center)<abs(best[key]['ask']-center): best[key]=c
    byg={}
    for c in sorted(best.values(),key=lambda c:-c['ask']): byg.setdefault(c['game'],[]).append(c)
    out=[]
    while any(byg.values()):
        for g in games:
            if byg.get(g): out.append(byg[g].pop(0))
    return out
S={}
for k,games in TK.items():
    for nm,lo,hi,ce,tg,po in (('m70',0.60,0.85,0.72,1700,True),('m62',0.52,0.75,0.62,1700,True),('m55',0.45,0.70,0.55,1700,True),('m62g',0.52,0.80,0.65,1700,False)):
        L=ladder(games,lo,hi,ce,po); p=1;i=0
        while i<len(L) and 1/p<tg: p*=L[i]['ask']; i+=1
        if 1/p>=tg*0.9: S[f'{k}_{nm}']=L[:i]
        print(k,nm,len(L),'legs',i,'posted',round(1/p))
json.dump({k:[(c['t'],c['side']) for c in v] for k,v in S.items()},open('sets.json','w'))
