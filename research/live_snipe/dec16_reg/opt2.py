import json,math,random,collections
K=json.load(open('usable.json'))
best={}
for l in K:
    if l['player'] not in best or l['ratio']>best[l['player']]['ratio']: best[l['player']]=l
C=list(best.values()); N=len(C)
la=[math.log(1/l['ask']) for l in C]; lr=[math.log(l['ratio']) for l in C]
def sc(l): return lr[l['stat_type'] in ()] if False else 0
def scoring_no(l): return l['side']=='no' and l['stat_type'] in ('points','threes')
def ok(idx):
    g=collections.Counter(C[i]['game'] for i in idx if scoring_no(C[i]))
    return max(g.values() or [0])<=3
def st(idx):
    return math.exp(sum(la[i] for i in idx)), math.exp(sum(lr[i] for i in idx))
def feasible(idx,fill):
    p,e=st(idx); return 8<=p<=20 and e*fill>=1.05
def anneal(fill,seed,iters=60000):
    rng=random.Random(seed)
    A=set();B=set()
    def val(S):
        if not S: return -5
        p,e=st(S)
        v=min(e*fill,1.05)/1.05*0 + (0 if 8<=p<=20 else -abs(math.log(p/ (8 if p<8 else 20)))*3)
        v+= min(e*fill/1.05,1.3)
        return v
    cur=val(A)+val(B); bestv=(-1,0); bs=None
    T0=0.3
    for it in range(iters):
        T=T0*(1-it/iters)+0.005
        i=rng.randrange(N); S=rng.choice([A,B]); other=B if S is A else A
        if i in S: S.remove(i); mv=('rm',S,i)
        elif i in other:
            if rng.random()<0.5: other.remove(i); S.add(i); mv=('mv',S,i,other)
            else: continue
        else: S.add(i); mv=('add',S,i)
        nv=val(A)+val(B)
        if nv>=cur or rng.random()<math.exp((nv-cur)/T): cur=nv
        else:
            if mv[0]=='rm': S.add(i)
            elif mv[0]=='add': S.remove(i)
            else: S.remove(i); other.add(i)
        cnt=sum(1 for X in (A,B) if ok(X) and feasible(X,fill))
        if cnt>bestv[0] or (cnt==bestv[0] and sum(st(X)[1] for X in (A,B) if feasible(X,fill))>bestv[1]):
            bestv=(cnt,sum(st(X)[1] for X in (A,B) if feasible(X,fill))); bs=(set(A),set(B))
    return bestv,bs
import sys
fill=float(sys.argv[1])
overall=None
for seed in range(6):
    bv,bs=anneal(fill,seed)
    print(seed,bv,flush=True)
    if overall is None or bv>overall[0]: overall=(bv,bs)
for X in overall[1]:
    p,e=st(X); print(len(X),'posted %.2f EV %.3f'%(p,e), 'feasible' if feasible(X,fill) else 'no')
    for i in sorted(X,key=lambda i:-lr[i]): print('   ',C[i]['t'],C[i]['ask'],C[i]['p_cal'],round(C[i]['ratio'],3))
json.dump([[C[i] for i in X] for X in overall[1]],open('opt2_%s.json'%fill,'w'),default=str)
