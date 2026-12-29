import json,re,math,random,collections,statistics as st
from sim import STEP,gdate,thr,est_next,load
T=load()
# distinct NO prop legs across all tickets (+dec10 box-graded final legs)
seen={}
for t in T:
    for l in t['legs']:
        if l['side']!='no' or l['series'] not in STEP or l['ask'] is None or l['act'] is None: continue
        if l['outcome'] not in('hit','miss'): continue
        if l.get('live'): continue
        k=l['ticker']
        if k not in seen: seen[k]=dict(l,game=re.match(r'^KX\w+?-(\w+)-',l['ticker']).group(1) if re.match(r'^KX\w+?-(\w+)-',l['ticker']) else k)
L=list(seen.values()); print('distinct NO prop legs',len(L), collections.Counter(x['date'][:7] for x in L))
def metrics(rs,k=0.4,n=1):
    h0=sum(r['outcome']=='hit' for r in rs)/len(rs); a0=st.mean(r['ask'] for r in rs)
    def nxt(a):
        for _ in range(n): a=est_next(a,k)
        return a
    h1=sum(r['act']<r['thr']+n*STEP[r['series']] for r in rs)/len(rs); a1=st.mean(nxt(r['ask']) for r in rs)
    # edge per ln-mult : sum ln(h/a)... use aggregate
    e0=math.log(h0/a0)/(-math.log(a0)); e1=math.log(h1/a1)/(-math.log(a1))
    return h0,a0,h1,a1,e0,e1
def boot(rs,k,n=1,B=1000,seed=7):
    random.seed(seed); games=collections.defaultdict(list)
    for r in rs: games[(r['date'],r['game'])].append(r)
    keys=list(games); out=[]
    for _ in range(B):
        s=[]
        for g in (random.choice(keys) for _ in keys): s+=games[g]
        m=metrics(s,k,n); out.append(m[5]-m[4])
    out.sort(); return out[int(.025*B)],out[int(.975*B)]
for name,sel in [('all',lambda x:True),('Oct28-Nov30',lambda x:x['date']<'2026-12-01'),('Dec1-4',lambda x:'2026-12-01'<=x['date']<='2026-12-04'),('Dec8-9',lambda x:'2026-12-08'<=x['date']<='2026-12-09'),('Dec10 (in-sample)',lambda x:x['date']=='2026-12-10')]:
    rs=[x for x in L if sel(x)]
    if len(rs)<10: continue
    print('==',name,len(rs))
    for n in (1,2):
        for k in (0.3,0.4,0.5):
            h0,a0,h1,a1,e0,e1=metrics(rs,k,n)
            ci=boot(rs,k,n,400) if (name in('all','Dec1-4','Oct28-Nov30') and k==0.4) else None
            print(f'  shift{n} k={k}: orig hit {h0:.3f} ask {a0:.3f} | shifted hit {h1:.3f} estask {a1:.3f} | edge/ln-mult orig {e0:+.3f} -> {e1:+.3f}', ('CI of diff (%.3f,%.3f)'%ci if ci else ''))
# break-even k
rs=L; h1=sum(r['act']<r['thr']+STEP[r['series']] for r in rs)/len(rs); a0=st.mean(r['ask'] for r in rs)
print('break-even k (shift1) = (1-h1)/(1-a0)=',round((1-h1)/(1-a0),3))
# by series
print('by series (shift1,k=.4)')
for s in STEP:
    rs=[x for x in L if x['series']==s]
    if len(rs)>=20: 
        h0,a0,h1,a1,e0,e1=metrics(rs,0.4,1); print(' ',s,len(rs),f'hit {h0:.3f}->{h1:.3f} ask {a0:.3f}->{a1:.3f} edge/lnmult {e0:+.3f}->{e1:+.3f}; BE k={(1-h1)/(1-a0):.2f}')
