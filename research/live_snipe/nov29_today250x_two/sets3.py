import json,math
C=json.load(open('pool.json'))
L=[c for c in C if c['model_p']>=0.65 and c['ask']<=c['model_p']+0.10 and c['ask']>=0.6]
L.sort(key=lambda c:(-c['ask'],-c['model_p']))
core=[c for c in L if c['ask']>=0.90]; R=[c for c in L if c['ask']<0.90]
A=R[0::2]; B=R[1::2]
def pm(s): return 1/math.prod(c['ask'] for c in s)
def build(own,other,tg):
    s=list(core); i=0
    while i<len(own) and (pm(s)<tg or len(s)<40): s.append(own[i]); i+=1
    j=0
    while len(s)<40 and j<len(other): s.append(other[j]); j+=1
    return s
S={}
for tag,own,oth in (('B1',A,B),('B2',B,A)):
    for tg in (450,600,800):
        s=build(own,oth,tg); S[f'{tag}_{tg}']=s
print('core',len(core),'R',len(R),'core posted',round(pm(core)))
for k,s in S.items(): print(k,len(s),round(pm(s)),'min ask',min(c['ask'] for c in s),'model>=.8',sum(c['model_p']>=0.8 for c in s),{g:sum(c['game']==g for c in s) for g in ('MINSAC','LACGSW','LVCLE')})
print('overlap B1_600/B2_600',len({c['t'] for c in S['B1_600']}&{c['t'] for c in S['B2_600']}))
json.dump({k:[c['t'] for c in v] for k,v in S.items()},open('sets.json','w'))
used={c['t'] for s in S.values() for c in s}
X=sorted([c for c in C if c['t'] not in used and c['model_p']>=0.60 and c['ask']<=c['model_p']+0.12 and c['ask']>=0.6],key=lambda c:-c['ask'])
print('extra pool',[(c['player'],c['ser'][4:],c['line'],c['ask'],c['model_p']) for c in X])
b1=S['B1_450']; b2=S['B2_450']; As=sorted(A,key=lambda c:-c['ask'])
S={'B1_base':b1,'B1_x2':b1+X[:2],'B1_drop2':sorted(b1,key=lambda c:-c['ask'])[:-2] if len(b1)>41 else b1,
   'B2_base':b2,'B2_x2':b2+X[:2],'B2_x4':b2+X[:4],'B2_A2':b2+As[:2],'B2_A4':b2+As[:4]}
for k,s in S.items(): print(k,len(s),round(pm(s)),'min ask',min(c['ask'] for c in s))
json.dump({k:[c['t'] for c in v] for k,v in S.items()},open('sets.json','w'))
