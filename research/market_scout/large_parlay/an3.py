import json,statistics as st,math,collections,random
random.seed(20261201)
rows=[json.loads(l) for l in open('/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl')]
R={r['rfq']:r for r in json.load(open('rounds3.json'))}
exec(open('an.py').read().split("def bs(")[0].split("random.seed")[0]) if False else None
def rank(a):
    s=sorted(range(len(a)),key=lambda i:a[i]);r=[0]*len(a);i=0
    while i<len(s):
        j=i
        while j+1<len(s) and a[s[j+1]]==a[s[i]]:j+=1
        for k in range(i,j+1):r[s[k]]=(i+j)/2+1
        i=j+1
    return r
def spear(x,y): return st.correlation(rank(x),rank(y))
disp=[]
for d in rows:
    yq=d.get('yes_quotes'); 
    if yq and d.get('rfq') in R and len(yq)>=2:
        ys=sorted(yq); disp.append((d['rfq'],len(ys),ys[0],ys[1],st.median(ys),d['rfq']))
print('rounds with >=2 yes_quotes',len(disp))
# best quote price vs 2nd-best, median: note for payouts: best yes price lowest. relative payout gain of best vs 2nd
g2=[ys1/ys0-1 for _,n,ys0,ys1,med,_ in disp]
gm=[med/ys0-1 for _,n,ys0,ys1,med,_ in disp]
print('best vs 2nd: payout advantage median',round(st.median(g2),3),'mean',round(st.mean(g2),3),'| best vs median quote payout advantage median',round(st.median(gm),3))
# by posted bucket
for lo,hi in [(0,100),(100,1000),(1000,1e9)]:
    s=[(a,b) for (rf,n,y0,y1,med,_),a,b in zip(disp,g2,gm) if lo<=R[rf]['posted']<hi]
    if s: print('posted',lo,hi,'n',len(s),'best-vs-2nd med',round(st.median(a for a,b in s),3),'best-vs-median med',round(st.median(b for a,b in s),3))
# n_quotes vs pct
nq=[(d['n_quotes'],R[d['rfq']]['pct']) for d in rows if d.get('n_quotes') and d.get('rfq') in R and 'posted_mult' in d]
nq={d['rfq']:d['n_quotes'] for d in rows if d.get('n_quotes') and d.get('rfq') in R}
x=[nq[k] for k in nq];y=[R[k]['pct'] for k in nq];print('n_quotes vs pct rho',round(spear(x,y),3),'n',len(x),'nq med',st.median(x))
# partial: within posted 1000-3000
k2=[k for k in nq if 1000<=R[k]['posted']<3000]
if len(k2)>5: print('within posted 1000-3000: rho',round(spear([nq[k] for k in k2],[R[k]['pct'] for k in k2]),3),len(k2))
k2=[k for k in nq if 100<=R[k]['posted']<1000]
if len(k2)>5: print('within posted 100-1000: rho',round(spear([nq[k] for k in k2],[R[k]['pct'] for k in k2]),3),len(k2))
# age for typed rows
ag=[(d['age_s'],R[d['rfq']]['pct'],d['pct_of_posted']) for d in rows if d.get('event')=='quotes' and d.get('age_s') is not None and d['rfq'] in R]
print('typed quotes rows with age',len(ag)); 
for lo,hi in [(0,20),(20,60),(60,1e9)]:
    s=[p for a,_,p in ag if lo<=a<hi]; print('age',lo,hi,len(s),round(st.median(s),3) if s else None)
# smooth: pct vs posted deciles
Rl=sorted(R.values(),key=lambda r:r['posted'])
for i in range(0,len(Rl),38):
    c=Rl[i:i+38];print('posted',round(c[0]['posted'],1),'-',round(c[-1]['posted'],1),'n',len(c),'pct med',round(st.median(r['pct'] for r in c),3),'q med',round(st.median(r['q'] for r in c),1))
# cap summary
print('quote max', max(r['q'] for r in R.values()), 'count q>=1000',sum(r['q']>=1000 for r in R.values()),'q>=1428',sum(r['q']>=1428 for r in R.values()))
# nfl probe family
