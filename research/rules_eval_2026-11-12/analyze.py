"""Out-of-sample evaluation of the Nov 12 Kalshi ticket rules (75% floor, one game per night, late placement, 100x+).
Sources: (H) every pregame leg on Kalshi combo tickets Oct 21-Nov 5 (history_legs.json; DISJOINT from the Nov 10-12 nights the rules were
derived from = out-of-sample for rule choice); (N) Nov 10-12 real legs (legs_graded_final.json; in-sample, shown for reference);
(P) NBA prop frozen panels Nov 5-12 (side legs, ask = actual side ask). Night/game-cluster bootstrap. Paper only."""
import json,math,random,re,gzip,collections
ROOT='/workspace/master-betting'
def gk(t):
    s=t.split('-');return s[1] if len(s)>1 else t
def uniq(L,src):
    out={}
    for l in L:
        if l['hit'] is None:continue
        k=(l['date'],l['ticker'],l['side'])
        if k not in out:out[k]=dict(src=src,night=l['date'],ticker=l['ticker'],game=l['date']+':'+gk(l['ticker']),p=l['p'],a=l['ask'],y=l['hit'],tickets={l['ticket']})
        else:out[k]['tickets'].add(l['ticket'])
    return list(out.values())
H=uniq(json.load(open('history_legs.json'))['legs'],'H');N=uniq(json.load(open('legs_graded_final.json'))['legs'],'N')
def boot(X,f,key='night',seed=11,B=2000):
    X=[x for x in X if f(x) is not None]
    if not X:return None
    G={};[G.setdefault(x[key],[]).append(f(x)) for x in X];gs=list(G);random.seed(seed);bs=[]
    for _ in range(B):
        s=[random.choice(gs) for _ in gs];v=[z for g in s for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return [round(sum(f(x) for x in X)/len(X),4),[round(bs[int(.025*B)],4),round(bs[int(.975*B)-1],4)]]
def wilson(k,n,z=1.96):
    if n==0:return None
    p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return [round(c-h,3),round(c+h,3)]
EDGES=[0,.65,.70,.75,.80,.85,.90,1.01]
def buckets(X,keyf,clus='night'):
    out={}
    for lo,hi in zip(EDGES,EDGES[1:]):
        B=[x for x in X if keyf(x) is not None and lo<=keyf(x)<hi]
        if not B:continue
        k=sum(x['y'] for x in B);A=[x for x in B if x['a'] is not None];Pm=[x for x in B if x['p'] is not None]
        out[f'{lo:.2f}-{min(hi,1):.2f}']=dict(n=len(B),clusters=len({x[clus] for x in B}),hit=round(k/len(B),3),wilson=wilson(k,len(B)),
          ask=round(sum(x['a'] for x in A)/len(A),3) if A else None,model=round(sum(x['p'] for x in Pm)/len(Pm),3) if Pm else None,
          hit_minus_ask=boot(A,lambda x:x['y']-x['a'],clus) if A else None)
    return out
mn=lambda x:min(x['p'],x['a']) if (x['p'] is not None and x['a'] is not None) else (x['a'] if x['a'] is not None else x['p'])
res={'counts':{'H_legs':len(H),'H_nights':len({x['night'] for x in H}),'N_legs':len(N)}}
res['H_by_min_model_ask']=buckets(H,mn);res['N_by_min_model_ask']=buckets(N,mn)
res['H_by_ask']=buckets(H,lambda x:x['a'])
# cutoff comparison: legs passing floor f on both
def floor(X,f):
    B=[x for x in X if x['p'] is not None and x['a'] is not None and min(x['p'],x['a'])>=f]
    k=sum(x['y'] for x in B);return dict(n=len(B),hit=round(k/len(B),3),ask=round(sum(x['a'] for x in B)/len(B),3),ratio=round(k/len(B)/(sum(x['a'] for x in B)/len(B)),4),
      hit_minus_ask=boot(B,lambda x:x['y']-x['a']),log_ratio_per_leg=boot(B,lambda x:x['y']-x['a']),
      per_night_ratio=boot(B,lambda x:x['y']/x['a']))
res['H_floor']={f:floor(H,f) for f in (0.65,0.70,0.75,0.80,0.85)}
res['N_floor']={f:floor(N,f) for f in (0.70,0.75,0.80)}
# model-minus-market gap
def gapb(X):
    out={}
    for lo,hi in ((-1,-.05),(-.05,.05),(.05,.10),(.10,1)):
        B=[x for x in X if x['p'] is not None and x['a'] is not None and lo<=x['p']-x['a']<hi]
        if B:out[f'{lo:+.2f}..{hi:+.2f}']=dict(n=len(B),hit=round(sum(x['y'] for x in B)/len(B),3),model=round(sum(x['p'] for x in B)/len(B),3),ask=round(sum(x['a'] for x in B)/len(B),3),
            hit_minus_ask=boot(B,lambda x:x['y']-x['a']),hit_minus_model=boot(B,lambda x:x['y']-x['p']))
    return out
res['H_gap']=gapb(H);res['N_gap']=gapb(N)
# same-game miss correlation (pairs of distinct legs, same night): same game vs different game
def paircorr(X):
    by=collections.defaultdict(list);[by[x['night']].append(x) for x in X if x['a'] is not None]
    S=[];D=[]
    for n,L in by.items():
        for i in range(len(L)):
            for j in range(i+1,len(L)):
                a,b=L[i],L[j];e=(a['y']-a['a'])*(b['y']-b['a'])/math.sqrt(a['a']*(1-a['a'])*b['a']*(1-b['a']))
                (S if a['game']==b['game'] else D).append(dict(night=n,game=a['game'],e=e,mm=(1-a['y'])*(1-b['y']),pa=1-a['a'],pb=1-b['a']))
    def sm(P,clus):
        return dict(pairs=len(P),std_resid_corr=boot(P,lambda x:x['e'],clus),joint_miss=round(sum(x['mm'] for x in P)/len(P),4),indep_miss=round(sum(x['pa']*x['pb'] for x in P)/len(P),4))
    return dict(same_game=sm(S,'game'),diff_game=sm(D,'night'))
res['H_paircorr']=paircorr(H);res['N_paircorr']=paircorr(N)
json.dump(res,open('analysis.json','w'),indent=1,default=list)
