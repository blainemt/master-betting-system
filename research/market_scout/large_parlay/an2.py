import json,math,random,statistics as st,collections,datetime
random.seed(20261201)
R=json.load(open('rounds2.json'))
def ceil_cc(x): return math.ceil(round(x*10000,6))/10000
def fee(C,P): return ceil_cc(C*P+0.07*C*P*(1-P))-C*P
def bs(v,B=5000):
    if len(v)<2:return float('nan'),float('nan')
    o=sorted(st.median([random.choice(v) for _ in v]) for _ in range(B));return o[int(.025*B)],o[int(.975*B)]
def pb(p): return 'a<10' if p<10 else 'b10-100' if p<100 else 'c100-500' if p<500 else 'd500-1000' if p<1000 else 'e1000-3000' if p<3000 else 'f3000+'
# all-in at $S stake: contracts C s.t. C*p+fee=S (solve by iteration)
def allin(q,S=1.0):
    p=1/q; C=S/p
    for _ in range(60):
        f=fee(C,p); C=(S-f)/p
    f=fee(C,p); return C,f,(C*p+f)
for r in R:
    C,f,cost=allin(r['q']); r['C']=C; r['fee']=f; r['cost']=cost
    r['allin_mult']=C/cost; r['pct_allin']=r['allin_mult']/r['posted']
    r['hurdle_vs_price']=cost/C/(1/r['q'])  # p_req/p
    r['hurdle_vs_ask']=cost/C*r['posted']    # p_req/Pask
    r['pb']=pb(r['posted'])
def line(l,rs,k='pct'):
    v=[r[k] for r in rs]
    if not v: return l+'|0'
    lo,hi=bs(v);return f"{l}|n={len(v)}|med {st.median(v):.3f}|CI[{lo:.3f},{hi:.3f}]|days={sorted({r['day'][5:] for r in rs})}"
print('Fee hurdle at $1 stake by quote multiple:')
for q in (50,100,250,500,750,1000,1500):
    C,f,cost=allin(q);print(q,'C',round(C,1),'fee',round(f,4),'cost',round(cost,4),'allin mult',round(C/cost,1),'p_req/p',round(cost/C*q,4))
print()
print('By posted bucket (pct = quoted/posted pre-fee; pct_allin after fee, $1 stake)')
for b in sorted({r['pb'] for r in R}):
    rs=[r for r in R if r['pb']==b]; print(b,line('pct',rs),'||',line('allin',rs,'pct_allin'))
print('\nBy posted bucket x leg bucket')
def nb(n): return '<=10' if n<=10 else '11-25' if n<=25 else '26-39' if n<=39 else '40+'
for b in sorted({r['pb'] for r in R}):
    for n in ['<=10','11-25','26-39','40+']:
        rs=[r for r in R if r['pb']==b and nb(r['n'])==n]
        if rs: print(b,n,line('',rs))
print('\nposted 1000-3000 only (cap region), by games / band / hour / day')
rs0=[r for r in R if r['pb']=='e1000-3000']
for g in sorted({r['games'] for r in rs0}): print('games',g,line('',[r for r in rs0 if r['games']==g]))
for lo,hi in [(0,6),(12,18),(18,24)]: print('hr',lo,hi,line('',[r for r in rs0 if lo<=r['hr']<hi]))
def band(g): return '<0.50' if g<.5 else '0.50-0.80' if g<.8 else '0.80-0.90' if g<.9 else '>=0.90'
for bd in ['0.50-0.80','0.80-0.90','>=0.90']: print('band',bd,line('',[r for r in rs0 if band(r['gm'])==bd]))
print('\nposted 100-1000 (quotable region) by games / band / day')
rs1=[r for r in R if r['pb'] in ('c100-500','d500-1000')]
for g in sorted({r['games'] for r in rs1}): print('games',g,line('',[r for r in rs1 if r['games']==g]))
for bd in ['0.50-0.80','0.80-0.90','>=0.90']: print('band',bd,line('',[r for r in rs1 if band(r['gm'])==bd]))
for d in sorted({r['day'] for r in rs1}): print('day',d,line('',[r for r in rs1 if r['day']==d]))
for n in ['<=10','11-25','26-39','40+']: print('legs',n,line('',[r for r in rs1 if nb(r['n'])==n]))
print('\nrounds with quote 700-1100x:')
rs2=[r for r in R if 700<=r['q']<=1100]
print(line('q700-1100 pct',rs2),line('allin',rs2,'pct_allin'),'hurdle vs ask med',st.median(r['hurdle_vs_ask'] for r in rs2),'vs price',st.median(r['hurdle_vs_price'] for r in rs2))
print('legs',collections.Counter(nb(r['n']) for r in rs2),'posted med',st.median(r['posted'] for r in rs2),'days',collections.Counter(r['day'] for r in rs2))
print('max pct_allin overall',max(r['pct_allin'] for r in R),'rounds with pct_allin>=1:',sum(r['pct_allin']>=1 for r in R),[ (r['n'],round(r['posted'],2),r['q'],r['day']) for r in R if r['pct_allin']>=1][:20])
# halves
half=len(R)//2
print('\nhalves pooled pct',line('H1',R[:half]),line('H2',R[half:]))
json.dump(R,open('rounds3.json','w'),default=str)
