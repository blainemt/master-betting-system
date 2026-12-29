"""Run PREREG.md exactly. Writes result.json."""
import json,math,random
R=json.load(open('rows.json'))['rows']
cl=lambda p:min(1-1e-4,max(1e-4,p));lg=lambda p:math.log(cl(p)/(1-cl(p)));S=lambda x:1/(1+math.exp(-x))
def ll(p,y):p=cl(p);return -(y*math.log(p)+(1-y)*math.log(1-p))
T=[('pts_le0','points',0),('pts_le1','points',1),('sog_le1','sog',1),('sog_le2','sog',2),('sog_le3','sog',3)]
X=[]
for r in R:
    for name,mk,k in T:
        if r['mk']!=mk:continue
        p=sum(r['pmf'][:k+1]);X.append(dict(t=name,g=r['g'],d=r['date'],p=p,y=int(r['y']<=k)))
tr=lambda x:x['d']<='2026-11-04'
def fit(Z):
    a,b=0.0,1.0
    for _ in range(50):  # Newton
        ga=gb=haa=hab=hbb=0
        for z in Z:
            x=lg(z['p']);q=S(a+b*x);e=q-z['y'];w=q*(1-q)
            ga+=e;gb+=e*x;haa+=w;hab+=w*x;hbb+=w*x*x
        det=haa*hbb-hab*hab;a-=(hbb*ga-hab*gb)/det;b-=(haa*gb-hab*ga)/det
    return a,b
P={t:fit([x for x in X if x['t']==t and tr(x)]) for t,_,_ in T}
for x in X:a,b=P[x['t']];x['q']=S(a+b*lg(x['p']))
te=[x for x in X if not tr(x)]
def boot(Z,f,seed=7):
    G={};[G.setdefault(z['g'],[]).append(f(z)) for z in Z];gs=list(G);random.seed(seed);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[u for g in s for u in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return round(sum(f(z) for z in Z)/len(Z),5),[round(bs[50],5),round(bs[1949],5)]
d=lambda z:ll(z['q'],z['y'])-ll(z['p'],z['y'])
out=dict(params={t:[round(a,3),round(b,3)] for t,(a,b) in P.items()},n_train=sum(tr(x) for x in X),n_test=len(te),games_test=len({x['g'] for x in te}),
 pooled_recal_minus_current=boot(te,d))
out['success']=out['pooled_recal_minus_current'][1][1]<0
for t,_,_ in T:
    Z=[x for x in te if x['t']==t];n=len(Z)
    out[t]=dict(n=n,hit=round(sum(z['y'] for z in Z)/n,3),model=round(sum(z['p'] for z in Z)/n,3),recal=round(sum(z['q'] for z in Z)/n,3),
       LL_cur=round(sum(ll(z['p'],z['y']) for z in Z)/n,4),LL_recal=round(sum(ll(z['q'],z['y']) for z in Z)/n,4),diff=boot(Z,d))
# calibration by bucket for P(points=0) (all dates, train/test split)
cb={}
for lab,f in (('train',tr),('test',lambda x:not tr(x))):
    Z=[x for x in X if x['t']=='pts_le0' and f(x)]
    for lo in (0.3,0.4,0.5,0.6,0.7,0.8):
        B=[z for z in Z if lo<=z['p']<lo+0.1]
        if B:cb[f'{lab}_{lo:.1f}']=dict(n=len(B),model=round(sum(z['p'] for z in B)/len(B),3),hit=round(sum(z['y'] for z in B)/len(B),3))
out['pts0_buckets']=cb
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
