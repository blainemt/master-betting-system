import sqlite3, re, json, math, datetime as dt, random, urllib.request, time, os
DB='/workspace/scratch/market_scout_2026-12-02/nw.db'; CACHE='/workspace/scratch/market_scout_2026-12-02/settle_cache.json'
c=sqlite3.connect('file:'+DB+'?mode=ro',uri=True)
PROPS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA','KXNHLGOAL','KXNHLPTS')
MON={m:i+1 for i,m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def gd(ev):
    m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})([A-Z]+)',ev); return (dt.date(2000+int(m[1]),MON[m[2]],int(m[3])),m[0]) if m else (None,None)
snap={}; dropped=0
cur=c.execute("select ticker,event_ticker,series,fetched_at,yes_bid,yes_ask,no_bid,no_ask from quote where series in (%s) order by ticker,fetched_at"%','.join('?'*len(PROPS)),PROPS)
for t,ev,s,fa,yb,ya,nb,na in cur:
    g,gk=gd(ev)
    if not g: continue
    if fa[:19] <= g.isoformat()+'T16:00:00': snap[t]=dict(t=t,ev=ev,s=s,g=g.isoformat(),gk=gk,fa=fa,ya=ya,na=na)
allt={t for (t,) in c.execute("select distinct ticker from quote where series in (%s)"%','.join('?'*len(PROPS)),PROPS)}
print('markets',len(allt),'with snapshot',len(snap))
res=json.load(open(CACHE)) if os.path.exists(CACHE) else {}
todo=sorted(t for t in snap if t not in res)
for i in range(0,len(todo),100):
    u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(todo[i:i+100]); j=None
    for k in range(4):
        try: j=json.load(urllib.request.urlopen(u,timeout=30)); break
        except Exception as ex: time.sleep(2+3*k)
    for m in (j or {}).get('markets',[]): res[m['ticker']]=[m.get('result'),m.get('settlement_value_dollars'),m.get('status')]
    if i%2000==0: json.dump(res,open(CACHE,'w')); print('fetched',i,len(res),flush=True)
    time.sleep(0.25)
json.dump(res,open(CACHE,'w'))
def fee(p,C): return math.ceil(round(0.07*C*p*(1-p)*100,6))/100/C
B=[('L1',0,.10),('L2',.10,.25),('M',.25,.75),('F2',.75,.90),('F3',.90,.95),('F4',.95,1.01)]
def bk(p): return next(b for b,lo,hi in B if lo<=p<hi)
sides=[]; cnt={}
for t,r in snap.items():
    rs=res.get(t); k=(rs or [None])[0]; cnt[k]=cnt.get(k,0)+1
    if k not in ('yes','no'): continue
    for side,a in (('YES',r['ya']),('NO',r['na'])):
        if a is None or not (0.01<a<0.99): continue
        pay=1.0 if k==side.lower() else 0.0
        sides.append(dict(t=t,s=r['s'],sport='nba' if 'NBA' in r['s'] else 'nhl',side=side,a=a,b=bk(a),pay=pay,g=r['g'],gk=r['gk']))
print('settle results',cnt,'sides',len(sides))
def roi(xs,C=1): cst=sum(x['a']+fee(x['a'],C) for x in xs); return sum(x['pay']-x['a']-fee(x['a'],C) for x in xs)/cst
out=[]
def cell(xs,lab):
    if len(xs)<30: return
    games=sorted({x['gk'] for x in xs}); by={}
    for x in xs: by.setdefault(x['gk'],[]).append(x)
    random.seed(20261202); bs=sorted(roi([x for gg in random.choices(games,k=len(games)) for x in by[gg]]) for _ in range(2000))
    dates=sorted(x['g'] for x in xs); mid=dates[len(dates)//2]
    h1=[x for x in xs if x['g']<mid]; h2=[x for x in xs if x['g']>=mid]
    d=dict(cell=lab,n=len(xs),games=len(games),roi1=round(roi(xs),4),roi100=round(roi(xs,100),4),lo=round(bs[50],4),hi=round(bs[1949],4),
           h1=round(roi(h1),4) if h1 else None,h2=round(roi(h2),4) if h2 else None,hit_minus_ask=round(sum(x['pay']-x['a'] for x in xs)/len(xs),4))
    conf='high' if d['lo']>0 and d['n']>=200 and d['games']>=40 and (d['h1'] or 0)>0 and (d['h2'] or 0)>0 else ('medium' if d['lo']>0 and d['n']>=100 and d['games']>=25 else 'low')
    d['conf']=conf; out.append(d)
for sp in ('nba','nhl'):
  for side in ('YES','NO'):
    for b,_,_ in B: cell([x for x in sides if x['sport']==sp and x['side']==side and x['b']==b],f'{sp} {side} {b}')
for s in PROPS:
  for side in ('YES','NO'):
    for b,_,_ in B: cell([x for x in sides if x['s']==s and x['side']==side and x['b']==b],f'{s} {side} {b}')
json.dump(dict(cells=out,counts=cnt,n_sides=len(sides)),open('/workspace/master-betting/research/market_scout/sweep8_H11_results.json','w'),indent=1)
for d in out:
    if not d['cell'].startswith('KX') or d['conf']!='low': print(d)
print('PASSING CELLS',[d['cell'] for d in out if d['conf']!='low'])
