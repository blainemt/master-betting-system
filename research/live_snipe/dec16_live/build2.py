import json,math,collections
exec(open('build.py').read().split('def pref')[0])
def pref(tgt,L):
    out=[];p=1
    for c in L:
        out.append(c);p*=c['ask']
        if 1/p>=tgt: return out
    return out
O=[c for c in L if c['g']!='26DEC16LALMIN']; LM=[c for c in L if c['g']=='26DEC16LALMIN']
A=sorted(L,key=lambda c:(c['ask'],c['side']!='no'))
T1=pref(3000,A)
T5=pref(1500,A[2:])
for n,T in (('D16_LIVE_1000',T1),('D16_LIVE_500',T5)):
    print(n,len(T),round(1/math.prod(c['ask'] for c in T),1),dict(collections.Counter(c['g'] for c in T)),dict(collections.Counter(c['side'] for c in T)))
print('overlap',len({c['t'] for c in T1}&{c['t'] for c in T5}))
json.dump(dict(D16_LIVE_1000=T1,D16_LIVE_500=T5),open('tickets.json','w'),indent=1)
