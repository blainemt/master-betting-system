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
            if r.get('est_allin'): d['allin']=float(r['est_allin'])
            d['filled']=float(r.get('filled_allin_mult') or 0)
for r in new:
    if r.get('event')=='skip' and isinstance(r.get('best'),list):
        for b in r['best']:
            k=key(r,b['tag'])
            if k in R and b.get('pct') is not None: R[k]['pcts'].append(float(b['pct']))
def fee(P,C): return math.ceil(round(0.07*P*(1-P)*C*100,6))/100
scored=[];unq=0
for k,d in R.items():
    if not d['pcts']: unq+=1; continue
    pct=max(d['pcts']); q=d['posted']*pct; P=1/q
    C=1/P; cost=P*C; allin=cost+fee(P,C)
    d.update(pct=pct, q=q, netpct=pct*cost/allin, tag=k)
    scored.append(d)
def rank(x):
    s=sorted(range(len(x)),key=lambda i:x[i]); r=[0]*len(x); i=0
    while i<len(s):
        j=i
        while j+1<len(s) and x[s[j+1]]==x[s[i]]: j+=1
        for t in range(i,j+1): r[s[t]]=(i+j)/2
        i=j+1
    return r
def sp(a,b):
    if len(a)<3: return float('nan')
    ra,rb=rank(a),rank(b); ma,mb=st.mean(ra),st.mean(rb)
    num=sum((x-ma)*(y-mb) for x,y in zip(ra,rb)); den=math.sqrt(sum((x-ma)**2 for x in ra)*sum((y-mb)**2 for y in rb))
    return num/den if den else float('nan')
def boot(S,f,reps=2000,seed=20261203):
    rnd=random.Random(seed); v=[]
    for _ in range(reps):
        s=[rnd.choice(S) for _ in S]; x=f(s)
        if not math.isnan(x): v.append(x)
    v.sort(); return v[int(.025*len(v))], v[int(.975*len(v))-1]
out={'n_rounds':len(R),'unquoted':unq,'scored':len(scored)}
f_a=lambda S: sp([d['posted'] for d in S],[d['pct'] for d in S])
out['H17a']=(f_a(scored), boot(scored,f_a))
for sl in ('Dec2','Dec3'):
    S=[d for d in scored if d['slate']==sl]; out['H17a_'+sl]=(len(S), f_a(S))
big=[d for d in scored if d['posted']>=750]
f_b=lambda S: st.median([d['netpct'] for d in S]) if S else float('nan')
out['H17b']=(len(big), f_b(big), boot(big,f_b) if big else None, (1/f_b(big)) if big else None)
for sl in ('Dec2','Dec3'):
    S=[d for d in big if d['slate']==sl]; out['H17b_'+sl]=(len(S), f_b(S))
out['H17c']=(max(d['q'] for d in scored), sum(d['q']>=1000 for d in scored), sum(d['q']>=1700 for d in scored))
# H17d pooled within-bucket ranks
pa,pb=[],[]
for lo,hi in ((0,300),(300,1000),(1000,1e12)):
    S=[d for d in scored if lo<=d['posted']<hi]
    if len(S)>=3:
        n=len(S); pa+= [x/(n-1) for x in rank([d['n_legs'] for d in S])]; pb+=[x/(n-1) for x in rank([d['pct'] for d in S])]
    out['bucket_%d'%lo]=(len(S), st.median([d['pct'] for d in S]) if S else None, sp([d['n_legs'] for d in S],[d['pct'] for d in S]) if len(S)>=3 else None)
out['H17d_pooled']=sp(pa,pb)
fills=[d for d in scored if d.get('filled')]
out['fills']=(len(fills), st.median([d['filled']/d['posted'] for d in fills]) if fills else None, sorted(round(d['filled']) for d in fills))
out['posted_range']=(min(d['posted'] for d in scored), max(d['posted'] for d in scored))
out['top_quotes']=sorted([(round(d['q']),round(d['posted']),round(d['pct'],3),d['n_legs'],d['slate']) for d in scored],reverse=True)[:8]
json.dump({'summary':out,'rounds':[{k:v for k,v in d.items() if k!='pcts'} for d in scored]},open('/workspace/master-betting/research/market_scout/sweep13_H17_results.json','w'),default=str,indent=1)
print(json.dumps(out,default=str,indent=0))
