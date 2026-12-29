import json,math,random,statistics as st,collections,datetime
R=json.load(open('rounds.json'))
random.seed(20261201)
def ceil_cc(x): return math.ceil(round(x*10000,6))/10000
def fee(C,P): return ceil_cc(C*P+0.07*C*P*(1-P))-C*P
def rank(a):
    s=sorted(range(len(a)),key=lambda i:a[i]);r=[0]*len(a);i=0
    while i<len(s):
        j=i
        while j+1<len(s) and a[s[j+1]]==a[s[i]]:j+=1
        for k in range(i,j+1):r[s[k]]=(i+j)/2+1
        i=j+1
    return r
def spear(x,y):
    if len(x)<3 or len(set(x))<2 or len(set(y))<2:return float('nan')
    return st.correlation(rank(x),rank(y))
def bs(vals,f=st.median,B=5000):
    if len(vals)<2:return (float('nan'),)*2
    o=sorted(f([random.choice(vals) for _ in vals]) for _ in range(B));return o[int(.025*B)],o[int(.975*B)]
def bsr(pairs,B=3000):
    if len(pairs)<5:return float('nan'),float('nan')
    o=[]
    for _ in range(B):
        s=[random.choice(pairs) for _ in pairs];o.append(spear([a for a,b in s],[b for a,b in s]))
    o=sorted(x for x in o if x==x);return o[int(.025*len(o))],o[int(.975*len(o))]
def dt(r): return datetime.datetime.fromisoformat(r['ts'])
for r in R: r['t']=dt(r); r['hr']=r['t'].hour; r['day']=r['t'].date().isoformat()
R.sort(key=lambda r:r['t'])
def nb(n): return '<=10' if n<=10 else '11-25' if n<=25 else '26-39' if n<=39 else '40+'
def bandf(g): return '<0.50' if g<.5 else '0.50-0.80' if g<.8 else '0.80-0.90' if g<.9 else '>=0.90'
out={}
def line(lbl,rs):
    v=[r['pct'] for r in rs]
    if not v: return f'{lbl}|0'
    lo,hi=bs(v)
    return f"{lbl}|{len(v)}|{st.median(v):.3f}|{st.mean(v):.3f}|[{lo:.3f},{hi:.3f}]|days={len({r['day'] for r in rs})}"
print('N rounds',len(R),'days',sorted({r['day'] for r in R}))
print('pooled',line('all',R))
# LP1
print('\nLP1 by leg bucket')
for b in ['<=10','11-25','26-39','40+']: print(line(b,[r for r in R if nb(r['n'])==b]))
x=[r['n'] for r in R];y=[r['pct'] for r in R];print('rho',spear(x,y),bsr(list(zip(x,y))))
# n-legs finer for posted >=
print('\nLP2 games within bucket')
for b in ['<=10','11-25','26-39','40+']:
    rs=[r for r in R if nb(r['n'])==b]
    print(b,'rho(games,pct)',round(spear([r['games'] for r in rs],[r['pct'] for r in rs]),3),'n',len(rs),'games range',min(r['games'] for r in rs) if rs else None,max(r['games'] for r in rs) if rs else None, bsr([(r['games'],r['pct']) for r in rs]))
    gc=collections.defaultdict(list)
    for r in rs: gc[r['games']].append(r)
    for g in sorted(gc): print('   games',g,line('',gc[g]))
print('\nLP3 SG')
for b in ['<=10','11-25','26-39','40+']:
    rs=[r for r in R if nb(r['n'])==b]
    a=[r for r in rs if r['sg']<=1.2];c=[r for r in rs if r['sg']>=2]
    print(b,line('SG<=1.2',a),'||',line('SG>=2',c))
print('share SG>=2',sum(r['sg']>=2 for r in R)/len(R))
print('\nLP4 band')
for b in ['<=10','11-25','26-39','40+']:
    for bd in ['<0.50','0.50-0.80','0.80-0.90','>=0.90']:
        rs=[r for r in R if nb(r['n'])==b and bandf(r['gm'])==bd]
        print(b,bd,line('',rs))
print('\nLP5 hour')
for lo,hi in [(0,6),(6,12),(12,18),(18,24)]:
    print(lo,hi,line('',[r for r in R if lo<=r['hr']<hi]))
# per-day
for d in sorted({r['day'] for r in R}): print(d,line('',[r for r in R if r['day']==d]))
json.dump(R,open('rounds2.json','w'),default=str)
