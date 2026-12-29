import json,math,collections
exec(open('build.py').read().split('def pref')[0])
A=sorted(L,key=lambda c:(c['ask'],c['side']!='no'))
seen=set(); B=[]
for c in A:
    p=c['t'].split('-')
    if c['ser'] in ('KXNHLPTS','KXNHLGOAL','KXNHLAST','KXNHLSOG'):
        k=('nhl',p[2])
        if k in seen: continue
        seen.add(k)
    B.append(c)
A=B
T1=A[:52]; T5=A[2:46]
for n,T in (('D16_LIVE_1000',T1),('D16_LIVE_500',T5)):
    print(n,len(T),round(1/math.prod(c['ask'] for c in T),1),dict(collections.Counter(c['g'] for c in T)))
json.dump(dict(D16_LIVE_1000=T1,D16_LIVE_500=T5),open('tickets.json','w'),indent=1)
