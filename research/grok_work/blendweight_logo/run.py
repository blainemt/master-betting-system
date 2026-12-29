"""Blend weight by market extremity, LOGO by date (pre-stated 2026-11-11 ~00:18 PT, before fitting):
q = sigmoid(w_b*logit(p_model) + (1-w_b)*logit(m)), bucket b by |m-0.5| (<0.15 near, >=0.15 far). w_b fit on 3 dates, applied to 4th.
SUCCESS iff held-out LL(q) < LL(fixed 50/50 prob blend) on >=3/4 dates AND pooled game-cluster CI of LL(q)-LL(5050) < 0.
Also report vs market alone (SUCCESS2: same criteria vs market). Paper only."""
import gzip,json,math,random
exec(open('../overshift_logo/run.py').read().split("def fit(rows)")[0])
B=lambda r:0 if abs(r['m']-0.5)<0.15 else 1
def q(r,w):return S(w[B(r)]*L(r['p'])+(1-w[B(r)])*L(r['m']))
def fit(rows):
    w=[0,0]
    for b in (0,1):
        X=[r for r in rows if B(r)==b];w[b]=min((sum(ll(q(r,[i/50]*2),r['y']) for r in X),i/50) for i in range(0,51))[1]
    return w
out={};allr=[]
for d in D:
    w=fit([r for k in D if k!=d for r in D[k]]);te=D[d]
    for r in te:r['q']=q(r,w);r['pb']=(r['p']+r['m'])/2
    n=len(te);f=lambda k:round(sum(ll(r[k],r['y']) for r in te)/n,4)
    out[d]=dict(n=n,w=w,LL_model=f('p'),LL_q=f('q'),LL_5050=f('pb'),LL_mkt=f('m'));allr+=te
def boot(k):
    G={};[G.setdefault(r['g'],[]).append(ll(r['q'],r['y'])-ll(r[k],r['y'])) for r in allr];gs=list(G);random.seed(7);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[x for g in s for x in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return round(sum(x for g in gs for x in G[g])/len(allr),4),[round(bs[50],4),round(bs[1949],4)]
w1=sum(out[d]['LL_q']<out[d]['LL_5050'] for d in D);w2=sum(out[d]['LL_q']<out[d]['LL_mkt'] for d in D)
a,ca=boot('pb');b,cb=boot('m')
out['pooled']=dict(n=len(allr),vs5050=dict(dLL=a,ci=ca,wins=w1),vsmkt=dict(dLL=b,ci=cb,wins=w2),full_w=fit(allr))
out['success_vs5050']=w1>=3 and ca[1]<0;out['success_vs_mkt']=w2>=3 and cb[1]<0
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
