import json,statistics as st,random,math
random.seed(20261201)
R=json.load(open('rounds3.json'))
def rank(a):
    s=sorted(range(len(a)),key=lambda i:a[i]);r=[0]*len(a);i=0
    while i<len(s):
        j=i
        while j+1<len(s) and a[s[j+1]]==a[s[i]]:j+=1
        for k in range(i,j+1):r[s[k]]=(i+j)/2+1
        i=j+1
    return r
def spear(x,y):
    if len(set(x))<2 or len(set(y))<2: return float('nan')
    return st.correlation(rank(x),rank(y))
def ci(f,B=2000):
    o=[]
    for _ in range(B):
        s=[random.choice(R) for _ in R];v=f(s)
        if v==v:o.append(v)
    o.sort();return round(o[int(.025*len(o))],3),round(o[int(.975*len(o))],3)
print('rho(posted,pct)',round(spear([r['posted'] for r in R],[r['pct'] for r in R]),3),ci(lambda s:spear([r['posted'] for r in s],[r['pct'] for r in s])))
def wb(s,key):  # mean within-posted-bucket rho(key,pct), buckets weighted by n
    tot=0;w=0
    for b in sorted({r['pb'] for r in s}):
        c=[r for r in s if r['pb']==b]
        if len(c)<8: continue
        v=spear([r[key] for r in c],[r['pct'] for r in c])
        if v==v: tot+=v*len(c);w+=len(c)
    return tot/w if w else float('nan')
for key in ('n','games','sg','gm'):
    print('within-posted-bucket rho',key,round(wb(R,key),3),ci(lambda s:wb(s,key)))
# LP4 diff in cap region (posted 1000-3000): band>=0.9 minus band 0.5-0.8
cr=[r for r in R if r['pb']=='e1000-3000']
def d4(s):
    a=[r['pct'] for r in s if r['pb']=='e1000-3000' and r['gm']>=.9];b=[r['pct'] for r in s if r['pb']=='e1000-3000' and .5<=r['gm']<.8]
    return st.median(a)-st.median(b) if a and b else float('nan')
print('LP4 cap region diff med(>=.90)-med(.5-.8)',round(d4(R),3),ci(d4),'n',sum(r['gm']>=.9 for r in cr),sum(.5<=r['gm']<.8 for r in cr))
# LP4 posted 100-1000
def d4b(s):
    a=[r['pct'] for r in s if r['pb'] in('c100-500','d500-1000') and r['gm']>=.8];b=[r['pct'] for r in s if r['pb'] in('c100-500','d500-1000') and r['gm']<.8]
    return st.median(a)-st.median(b) if a and b else float('nan')
print('LP4 100-1000 (>=.8 minus <.8)',round(d4b(R),3),ci(d4b))
# 40+ legs, games 10 vs 3
def d2(s):
    a=[r['pct'] for r in s if r['n']>=40 and r['games']>=6];b=[r['pct'] for r in s if r['n']>=40 and r['games']<=4]
    return st.median(a)-st.median(b) if a and b else float('nan')
print('LP2 40+ legs: median(games>=6)-median(games<=4)',round(d2(R),3),ci(d2),sum(r['n']>=40 and r['games']>=6 for r in R),sum(r['n']>=40 and r['games']<=4 for r in R))
# sessions / sources
import collections
print(collections.Counter((r['day'],r['src'].split('_')[0]+'_'+r['src'].split('_')[1]) for r in R))
# 700-1100x quote hurdle summary
rs=[r for r in R if 700<=r['q']<=1100]
h=sorted(r['hurdle_vs_ask'] for r in rs);print('hurdle vs ask: min/med/max',round(h[0],2),round(st.median(h),2),round(h[-1],2),len(h))
for n in (14,25,40,60,100):
    print('per-leg lift needed n',n,round(st.median(h)**(1/n),4))
# any bucket with pct_allin>=1 ; list rounds pct>=1.07
print('rounds pct>=1.07 (pre-fee parity after fee):',[(r['tag'],r['n'],round(r['posted'],1),r['q'],round(r['pct'],3),r['day']) for r in R if r['pct']>=1.07])
print('rounds with posted>=100 and pct>=0.9:',[(r['tag'],r['n'],round(r['posted'],1),r['q'],round(r['pct'],3)) for r in R if r['posted']>=100 and r['pct']>=0.9])
# halves
half=len(R)//2
for nm,rs in (('H1',R[:half]),('H2',R[half:])): print(nm,len(rs),round(st.median(r['pct'] for r in rs),3),'posted med',round(st.median(r['posted'] for r in rs),1))
