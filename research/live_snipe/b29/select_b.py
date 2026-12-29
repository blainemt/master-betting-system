# B1/B2: base strong stacks + 60-75% legs (Calibrated 0.60-0.80) to reach ~700-1000x after haircut.
import json,math
exec(open('research/live_snipe/b29/select.py').read().split("mode=sys.argv[1]")[0].replace('import json,math,sys','import json,math,sys\nsys.argv=["x","none"]'))
A1=json.load(open('/tmp/b29_big.json')); A2=json.load(open('/tmp/b29_soft.json'))
ek=lambda r: r['event']+'|'+(r.get('player') or '')
pool=[r for r in R if clean(r) and .60<=r['cal']<.80 and .55<=r['ask']<=.82 and r['model']>=r['ask']-.05]
# one rung per event: the one with cal closest to .70
best={}
for r in pool:
    k=ek(r)
    if k not in best or abs(r['cal']-.70)<abs(best[k]['cal']-.70): best[k]=r
P=sorted(best.values(),key=lambda r:-r['cal'])
print('pool events',len(P))
def build(base,used_other,target):
    legs=list(base); used={ek(r) for r in base}; p=math.prod(r['ask'] for r in legs)
    for r in P:
        if p<=target: break
        if ek(r) in used or ek(r) in used_other: continue
        legs.append(r); used.add(ek(r)); p*=r['ask']
    return legs,p
TARGET=0.0012/2.46   # fill ~0.0012 (~830x) at gt20 haircut 2.46
B1,p1=build(A1,set(),TARGET)
B2,p2=build(A2,{ek(r) for r in B1[len(A1):]},TARGET)
if p2>TARGET: B2,p2=build(A2,set(),TARGET)   # allow overlap only if needed
for name,L,p in (('B1',B1,p1),('B2',B2,p2)):
    j=math.prod(r['cal'] for r in L)
    print(name,len(L),'prod',f'{p:.2e}','exp mult',round(1/(p*2.46)),'joint cal',f'{j:.2e}')
    for r in L[len(A1 if name=='B1' else A2):]: print('   +',r['game'],(r.get('player') or '')[:18],r['desc'][:36],r['ask'],round(r['model'],3),round(r['cal'],3))
    json.dump(L,open(f'/tmp/b29_{name}.json','w'))
