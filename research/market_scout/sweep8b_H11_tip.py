import sqlite3, re, json, math, datetime as dt, random, urllib.request, time, os, itertools
S='/workspace/scratch/market_scout_2026-12-02/'; DB=S+'nw.db'; CACHE=S+'settle_cache.json'
c=sqlite3.connect('file:'+DB+'?mode=ro',uri=True)
PROPS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA','KXNHLGOAL','KXNHLPTS')
ALT={'GS':['GSW'],'NO':['NOP'],'NY':['NYK'],'SA':['SAS'],'UTAH':['UTA'],'WSH':['WAS','WSH'],'LA':['LAK','LA'],'NJ':['NJD','NJ'],'SJ':['SJS','SJ'],'TB':['TBL','TB'],'UTA':['UTA','UTAH']}
ET=dt.timezone(dt.timedelta(hours=-5))
tips={}
for g in json.load(open(S+'espn_tips.json')):
    t=dt.datetime.fromisoformat(g['date'].replace('Z','+00:00')); d=t.astimezone(ET).strftime('%y%b%d').upper()
    for a,h in itertools.product([g['away']]+ALT.get(g['away'],[]),[g['home']]+ALT.get(g['home'],[])): tips[(g['lg'],d+a+h)]=t
sweep8_games={json.dumps(None)}
prev=json.load(open('/workspace/master-betting/research/market_scout/sweep8_H11_results.json'))
MON={m:i+1 for i,m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
evkeys={}; unmatched=set()
for (ev,s) in c.execute("select distinct event_ticker,series from quote where series in (%s)"%','.join('?'*len(PROPS)),PROPS):
    k=ev.split('-',1)[1]; lg='nba' if 'NBA' in s else 'nhl'
    if (lg,k) in tips: evkeys[ev]=(tips[(lg,k)],k)
    else: unmatched.add(k)
print('events matched',len(evkeys),'unmatched game keys',len(unmatched),sorted(unmatched)[:15])
# sweep-8 game set: games that had an 11AM snapshot (recompute)
g8=set()
snap={}
P=lambda s: dt.datetime.fromisoformat(s.replace('Z','+00:00'))
cur=c.execute("select ticker,event_ticker,series,fetched_at,yes_ask,no_ask from quote where series in (%s) order by ticker,fetched_at"%','.join('?'*len(PROPS)),PROPS)
for t,ev,s,fa,ya,na in cur:
    k=ev.split('-',1)[1]; m=re.match(r'(\d{2})([A-Z]{3})(\d{2})',k)
    gd=dt.date(2000+int(m[1]),MON[m[2]],int(m[3]))
    if fa[:19]<=gd.isoformat()+'T16:00:00': g8.add(k)
    if ev not in evkeys: continue
    tip,_=evkeys[ev]; f=P(fa)
    if tip-dt.timedelta(hours=6)<=f<=tip-dt.timedelta(minutes=30): snap[t]=dict(s=s,gk=k,g=tip.isoformat(),ya=ya,na=na)
print('markets with tip-30 snapshot',len(snap),'games',len({v['gk'] for v in snap.values()}),'sweep8 games',len(g8))
res=json.load(open(CACHE)) if os.path.exists(CACHE) else {}
todo=sorted(t for t in snap if t not in res)
for i in range(0,len(todo),100):
    u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(todo[i:i+100]); j=None
    for k in range(4):
        try: j=json.load(urllib.request.urlopen(u,timeout=30)); break
        except Exception: time.sleep(2+3*k)
    for m in (j or {}).get('markets',[]): res[m['ticker']]=[m.get('result'),m.get('settlement_value_dollars'),m.get('status')]
    if i%3000==0: json.dump(res,open(CACHE,'w')); print('fetched',i,len(todo),flush=True)
    time.sleep(0.25)
json.dump(res,open(CACHE,'w'))
def fee(p,C): return math.ceil(round(0.07*C*p*(1-p)*100,6))/100/C
B=[('L1',0,.10),('L2',.10,.25),('M',.25,.75),('F2',.75,.90),('F3',.90,.95),('F4',.95,1.01)]
bk=lambda p: next(b for b,lo,hi in B if lo<=p<hi)
sides=[]; cnt={}
for t,r in snap.items():
    k=(res.get(t) or [None])[0]; cnt[k]=cnt.get(k,0)+1
    if k not in ('yes','no'): continue
    for side,a in (('YES',r['ya']),('NO',r['na'])):
        if a is None or not (0.01<a<0.99): continue
        sides.append(dict(s=r['s'],sport='nba' if 'NBA' in r['s'] else 'nhl',side=side,a=a,b=bk(a),pay=1.0 if k==side.lower() else 0.0,g=r['g'],gk=r['gk'],clean=r['gk'] not in g8))
print('settle',cnt,'sides',len(sides),'clean sides',sum(x['clean'] for x in sides))
def roi(xs,C=1): cst=sum(x['a']+fee(x['a'],C) for x in xs); return sum(x['pay']-x['a']-fee(x['a'],C) for x in xs)/cst
out=[]
def cell(xs,lab):
    if len(xs)<30: return
    games=sorted({x['gk'] for x in xs}); by={}
    for x in xs: by.setdefault(x['gk'],[]).append(x)
    random.seed(20261202); bs=sorted(roi([x for gg in random.choices(games,k=len(games)) for x in by[gg]]) for _ in range(2000))
    ds=sorted(x['g'] for x in xs); mid=ds[len(ds)//2]; h1=[x for x in xs if x['g']<mid]; h2=[x for x in xs if x['g']>=mid]
    d=dict(cell=lab,n=len(xs),games=len(games),roi1=round(roi(xs),4),roi100=round(roi(xs,100),4),lo=round(bs[50],4),hi=round(bs[1949],4),h1=round(roi(h1),4) if h1 else None,h2=round(roi(h2),4) if h2 else None,hit_minus_ask=round(sum(x['pay']-x['a'] for x in xs)/len(xs),4))
    d['conf']='high' if d['lo']>0 and d['n']>=200 and d['games']>=40 and (d['h1'] or 0)>0 and (d['h2'] or 0)>0 else ('medium' if d['lo']>0 and d['n']>=100 and d['games']>=25 else 'low')
    out.append(d)
for setname,flt in (('clean',lambda x:x['clean']),('full',lambda x:True)):
  for sp in ('nba','nhl'):
    for side in ('YES','NO'):
      for b,_,_ in B: cell([x for x in sides if flt(x) and x['sport']==sp and x['side']==side and x['b']==b],f'{setname} {sp} {side} {b}')
  for s in PROPS:
    for side in ('YES','NO'):
      for b,_,_ in B: cell([x for x in sides if flt(x) and x['s']==s and x['side']==side and x['b']==b],f'{setname} {s} {side} {b}')
json.dump(dict(cells=out,counts=cnt,n_sides=len(sides),unmatched=sorted(unmatched)),open('/workspace/master-betting/research/market_scout/sweep8b_H11_results.json','w'),indent=1)
for d in out:
    if (d['cell'].split()[1] in ('nba','nhl')) or d['conf']!='low': print(d)
print('PASSING',[d['cell'] for d in out if d['conf']!='low'])
