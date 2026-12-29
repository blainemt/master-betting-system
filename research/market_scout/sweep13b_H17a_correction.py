# Sweep 13 post-hoc correction (Dec 3 2026): H17a ratio artifact check per Blindspots pass 58.
# Extraction identical to sweep13_H17_score.py (copied verbatim), then direct tests.
import json, random, math, statistics as st
rows=[json.loads(l) for l in open('/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl')]
new=[r for r in rows if str(r.get('ts_pt',''))>='2026-12-01T17:45']
R={}
def key(r,tag): return (r['source'], tag)
for r in new:
    if r.get('tag') and r.get('posted_mult'):
        k=key(r,r['tag']); d=R.setdefault(k,{'pcts':[], 'allin':None})
        d['posted']=float(r['posted_mult']); d['n_legs']=int(r['n_legs']); d['slate']='Dec2' if r['ts_pt']<'2026-12-03' else 'Dec3'
        if r.get('pct_of_posted_quote'):
            d['pcts'].append(float(r['pct_of_posted_quote']))
for r in new:
    if r.get('event')=='skip' and isinstance(r.get('best'),list):
        for b in r['best']:
            k=key(r,b['tag'])
            if k in R and b.get('pct') is not None: R[k]['pcts'].append(float(b['pct']))
# Pin to the exact 44 rounds scored in sweep 13 (log has grown since 2:15 PM PT Dec 3).
ORIG={tuple(r['tag']) for r in json.load(open('/workspace/master-betting/research/market_scout/sweep13_H17_results.json'))['rounds']}
S=[]
for k,d in R.items():
    if not d['pcts'] or k not in ORIG: continue
    pct=max(d['pcts']); S.append(dict(tag=list(k),posted=d['posted'],q=d['posted']*pct,pct=pct,n_legs=d['n_legs'],slate=d['slate']))
assert len(S)==44, len(S)
def rank(x):
    s=sorted(range(len(x)),key=lambda i:x[i]); r=[0]*len(x); i=0
    while i<len(s):
        j=i
        while j+1<len(s) and x[s[j+1]]==x[s[i]]: j+=1
        for t in range(i,j+1): r[s[t]]=(i+j)/2
        i=j+1
    return r
def sp(a,b):
    ra,rb=rank(a),rank(b); ma,mb=st.mean(ra),st.mean(rb)
    num=sum((x-ma)*(y-mb) for x,y in zip(ra,rb)); den=math.sqrt(sum((x-ma)**2 for x in ra)*sum((y-mb)**2 for y in rb))
    return num/den if den else float('nan')
def q(v,p): v=sorted(v); return v[min(len(v)-1,max(0,int(p*len(v))))]
def ci(v): v=[x for x in v if not math.isnan(x)]; return [q(v,.025),q(v,.5),q(v,.975)]
REPS=5000; out={'n':len(S)}
P=[d['posted'] for d in S]; Q=[d['q'] for d in S]
# 1. H17a observed + permutation null (shuffle q, independent of posted)
obs=sp(P,[a/b for a,b in zip(Q,P)]); rnd=random.Random(1); null=[]
for _ in range(REPS):
    qq=Q[:]; rnd.shuffle(qq); null.append(sp(P,[a/b for a,b in zip(qq,P)]))
out['H17a_ratio_rho']=obs
out['H17a_perm_null_med_95']=[st.median(null),q(null,.025),q(null,.975)]
out['H17a_perm_frac_null_more_negative_or_equal']=sum(x<=obs for x in null)/REPS
# per slate null too
for sl in ('Dec2','Dec3'):
    T=[d for d in S if d['slate']==sl]; p=[d['posted'] for d in T]; qv=[d['q'] for d in T]
    o=sp(p,[a/b for a,b in zip(qv,p)]); nl=[]
    for _ in range(REPS):
        qq=qv[:]; rnd.shuffle(qq); nl.append(sp(p,[a/b for a,b in zip(qq,p)]))
    out['H17a_'+sl]=dict(n=len(T),rho=o,null_med_95=[st.median(nl),q(nl,.025),q(nl,.975)],frac_null_le_obs=sum(x<=o for x in nl)/REPS)
# 2. direct Spearman(posted,q) + bootstrap
rb=random.Random(2); bs=[]
for _ in range(REPS):
    s=[rb.choice(S) for _ in S]; bs.append(sp([d['posted'] for d in s],[d['q'] for d in s]))
out['rho_posted_q']=sp(P,Q); out['rho_posted_q_boot']=ci(bs)
for sl in ('Dec2','Dec3'):
    T=[d for d in S if d['slate']==sl]; out['rho_posted_q_'+sl]=(len(T),sp([d['posted'] for d in T],[d['q'] for d in T]))
# 3. piecewise log-log: log q = a + b1*x + b2*max(0,x-log k); slope above = b1+b2
def ols(X,y):
    n=len(X[0]); A=[[sum(r[i]*r[j] for r in X) for j in range(n)] for i in range(n)]; b=[sum(r[i]*yy for r,yy in zip(X,y)) for i in range(n)]
    for i in range(n):
        piv=max(range(i,n),key=lambda r:abs(A[r][i])); A[i],A[piv]=A[piv],A[i]; b[i],b[piv]=b[piv],b[i]
        if abs(A[i][i])<1e-12: return None,float('inf')
        for r in range(n):
            if r!=i:
                f=A[r][i]/A[i][i]; A[r]=[a-f*c for a,c in zip(A[r],A[i])]; b[r]-=f*b[i]
    beta=[b[i]/A[i][i] for i in range(n)]
    sse=sum((yy-sum(c*v for c,v in zip(beta,r)))**2 for r,yy in zip(X,y)); return beta,sse
KS=[300,400,500,600,700,750,800,900,1000,1100,1200,1300,1500]
def fit(s,k=None):
    x=[math.log(d['posted']) for d in s]; y=[math.log(d['q']) for d in s]
    best=None
    for kk in ([k] if k else KS):
        lk=math.log(kk)
        if sum(xx>lk for xx in x)<4 or sum(xx<=lk for xx in x)<4: continue
        X=[[1,xx,max(0,xx-lk)] for xx in x]; beta,sse=ols(X,y)
        if beta and (best is None or sse<best[2]): best=(kk,beta,sse)
    return best
def linfit(s):
    x=[math.log(d['posted']) for d in s]; y=[math.log(d['q']) for d in s]; return ols([[1,xx] for xx in x],y)
pw=fit(S); lin=linfit(S)
n=len(S); out['loglog_linear']=dict(slope=lin[0][1],sse=lin[1])
out['piecewise_free_k']=dict(k=pw[0],slope_below=pw[1][1],slope_above=pw[1][1]+pw[1][2],sse=pw[2],
    F_vs_linear=((lin[1]-pw[2])/2)/(pw[2]/(n-4)))  # 2 extra params (k, hinge); approx only
pw750=fit(S,750); out['piecewise_k750']=dict(slope_below=pw750[1][1],slope_above=pw750[1][1]+pw750[1][2],sse=pw750[2])
rb=random.Random(3); bk=[];ba=[];bbel=[];b750=[]
for _ in range(REPS):
    s=[rb.choice(S) for _ in S]; f=fit(s); g=fit(s,750)
    if f: bk.append(f[0]); ba.append(f[1][1]+f[1][2]); bbel.append(f[1][1])
    if g: b750.append(g[1][1]+g[1][2])
out['piecewise_free_k_boot']=dict(slope_above=ci(ba),slope_below=ci(bbel),k=ci(bk),frac_slope_above_le_0=sum(v<=0 for v in ba)/len(ba))
out['piecewise_k750_boot_slope_above']=ci(b750); out['k750_frac_slope_above_le_0']=sum(v<=0 for v in b750)/len(b750)
# simple: OLS slope of log q on log posted within posted>=750 only
hi=[d for d in S if d['posted']>=750]; hl=linfit(hi); rb=random.Random(4); bh=[]
for _ in range(REPS):
    s=[rb.choice(hi) for _ in hi]
    if len(set(d['posted'] for d in s))>2: bh.append(linfit(s)[0][1])
out['ge750_only']=dict(n=len(hi),slope=hl[0][1],boot=ci(bh),rho_posted_q=sp([d['posted'] for d in hi],[d['q'] for d in hi]),
    rho_legs_q=sp([d['n_legs'] for d in hi],[d['q'] for d in hi]))
# 4. bucket medians
def bk_(lo,hi_):
    T=[d for d in S if lo<=d['posted']<hi_]; return dict(n=len(T),median_q=st.median([d['q'] for d in T]) if T else None,
        quotes=sorted(round(d['q']) for d in T))
out['buckets']={'<300':bk_(0,300),'300-750':bk_(300,750),'750-1500':bk_(750,1500),'>=1500':bk_(1500,1e12)}
# bootstrap diff of medians 750-1500 vs >=1500
A=[d['q'] for d in S if 750<=d['posted']<1500]; B=[d['q'] for d in S if d['posted']>=1500]; rb=random.Random(5)
dm=[st.median([rb.choice(B) for _ in B])-st.median([rb.choice(A) for _ in A]) for _ in range(REPS)]
out['median_diff_ge1500_minus_750_1500']=dict(obs=st.median(B)-st.median(A),boot=ci(dm))
# 5. H17d within-bucket legs vs pct: permutation null (shuffle q within bucket)
def pooled(s_by_b,key_y):
    pa,pb=[],[]
    for T in s_by_b:
        m=len(T); pa+=[x/(m-1) for x in rank([d['n_legs'] for d in T])]; pb+=[x/(m-1) for x in rank([key_y(d) for d in T])]
    return sp(pa,pb)
BK=[[d for d in S if lo<=d['posted']<h] for lo,h in ((0,300),(300,1000),(1000,1e12))]
o_pct=pooled(BK,lambda d:d['pct']); o_q=pooled(BK,lambda d:d['q']); nl=[]; rp=random.Random(6)
for _ in range(REPS):
    BB=[]
    for T in BK:
        qs=[d['q'] for d in T]; rp.shuffle(qs); BB.append([dict(d,q=qq,pct=qq/d['posted']) for d,qq in zip(T,qs)])
    nl.append(pooled(BB,lambda d:d['pct']))
out['H17d']=dict(pooled_rho_legs_pct=o_pct,pooled_rho_legs_q=o_q,perm_null_med_95=[st.median(nl),q(nl,.025),q(nl,.975)],frac_null_le_obs=sum(x<=o_pct for x in nl)/REPS,
    rho_legs_posted_within=pooled([[dict(d,q=d['posted']) for d in T] for T in BK],lambda d:d['q']))
out['quotes_ge1000']=[dict(q=round(d['q']),posted=round(d['posted']),legs=d['n_legs'],slate=d['slate']) for d in S if d['q']>=1000]
out['le20legs_ge750posted']=[(round(d['q']),round(d['posted']),d['n_legs']) for d in sorted(hi,key=lambda d:-d['q']) if d['n_legs']<=20]
out['gt20legs_ge750posted']=[(round(d['q']),round(d['posted']),d['n_legs']) for d in sorted(hi,key=lambda d:-d['q']) if d['n_legs']>20]
json.dump(out,open('/workspace/master-betting/research/market_scout/sweep13b_H17a_correction_results.json','w'),indent=1,default=str)
print(json.dumps(out,indent=1,default=str))
