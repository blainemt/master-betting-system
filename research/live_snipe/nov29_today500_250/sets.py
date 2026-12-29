import json,math
C=json.load(open('pool.json'))
G=['ATLNYK','DENTOR','NOPPOR','ORLDET','LACGSW','MINSAC']
best={}
for c in C:
    if c['exist'] or c['model_p']<0.75 or c['ask']>c['model_p']+0.05 or c['ask']<0.70: continue
    key=(c['player'],c['ser'])
    if key not in best or c['ask']>best[key]['ask']: best[key]=c
allb=sorted(best.values(),key=lambda c:-c['ask'])
first={(c['player'],c['ser']):c for c in allb};extra=[]
byg={}
for c in sorted(first.values(),key=lambda c:(-c['ask'],-c['model_p'])): byg.setdefault(c['game'],[]).append(c)
L=[]
while any(byg.values()):
    for g in G:
        if byg.get(g): L.append(byg[g].pop(0))
def upto(tg):
    p=1;i=0
    while i<len(L) and 1/p<tg: p*=L[i]['ask']; i+=1
    return L[:i],1/p
S={}
for tag,tg in (('A_900',900),('A_1200',1200),('A_1500',1500),('B_450',450),('B_600',600),('B_750',750),('A_1800',1800),('A_2200',2200)):
    b,pm=upto(tg); S[tag]=b; print(tag,len(b),round(pm),'minask',min(c['ask'] for c in b))
safe=[c for c in extra if c['ask']>=0.93 and c['model_p']>=0.90]
print('safe extras',[(c['player'],c['ser'][5:],c['ask']) for c in safe])
for base in ('A_1200','B_600'):
    for j in (2,4,6):
        if len(safe)>=j: S[f'{base}+{j}safe']=S[base]+safe[:j]
print('ladder len',len(L),'total posted',round(1/math.prod(c['ask'] for c in L)))
json.dump({k:[c['t'] for c in v] for k,v in S.items()},open('sets.json','w'))
def window(N,tg):
    for s in range(0,len(L)-N+1):
        W=L[s:s+N]
        if 1/math.prod(c['ask'] for c in W)>=tg: return W
for tag,N,tg in (('A_w45_1000',45,1000),('A_w55_1000',55,1000),('B_w45_500',45,500),('B_w55_500',55,500)):
    W=window(N,tg)
    if W: S[tag]=W; print(tag,len(W),round(1/math.prod(c['ask'] for c in W)),'minask',min(c['ask'] for c in W),'maxask',max(c['ask'] for c in W))
json.dump({k:[c['t'] for c in v] for k,v in S.items()},open('sets.json','w'))
