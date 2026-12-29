import sqlite3, re, json, math, datetime as dt, random, urllib.request, time, os, itertools
S='/workspace/scratch/market_scout_2026-12-07/'; DB=S+'nw.db'; CACHE=S+'settle_cache.json'; TIPS=S+'espn_tips.json'
OUT='/workspace/master-betting/research/market_scout/sweep14_H19_results.json'
c=sqlite3.connect('file:'+DB+'?mode=ro',uri=True)
PROPS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA','KXNHLGOAL','KXNHLPTS')
DATES=('26DEC03','26DEC04','26DEC05','26DEC06')
ALT={'GS':['GSW'],'NO':['NOP'],'NY':['NYK'],'SA':['SAS'],'UTAH':['UTA'],'WSH':['WAS','WSH'],'LA':['LAK','LA'],'NJ':['NJD','NJ'],'SJ':['SJS','SJ'],'TB':['TBL','TB'],'UTA':['UTA','UTAH']}
ET=dt.timezone(dt.timedelta(hours=-5))
if not os.path.exists(TIPS):
    gs=[]
    for lg,path in (('nba','basketball/nba'),('nhl','hockey/nhl')):
        for d in ('20261203','20261204','20261205','20261206'):
            j=json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={d}',timeout=30))
            for e in j.get('events',[]):
                cs=e['competitions'][0]['competitors']; h=[x for x in cs if x['homeAway']=='home'][0]; a=[x for x in cs if x['homeAway']=='away'][0]
                gs.append(dict(lg=lg,date=e['date'],away=a['team']['abbreviation'],home=h['team']['abbreviation']))
    json.dump(gs,open(TIPS,'w'))
tips={}
for g in json.load(open(TIPS)):
    t=dt.datetime.fromisoformat(g['date'].replace('Z','+00:00')); d=t.astimezone(ET).strftime('%y%b%d').upper()
    for a,h in itertools.product([g['away']]+ALT.get(g['away'],[]),[g['home']]+ALT.get(g['home'],[])): tips[(g['lg'],d+a+h)]=t
P=lambda s: dt.datetime.fromisoformat(s.replace('Z','+00:00'))
evkeys={}; unmatched=set(); snap={}
cur=c.execute("select ticker,event_ticker,series,fetched_at,yes_ask,no_ask from quote where series in (%s) and fetched_at>'2026-12-02T12' order by ticker,fetched_at"%','.join('?'*len(PROPS)),PROPS)
for t,ev,s,fa,ya,na in cur:
    k=ev.split('-',1)[1]
    if k[:7] not in DATES: continue
    lg='nba' if 'NBA' in s else 'nhl'
    if (lg,k) not in tips: unmatched.add(k); continue
    tip=tips[(lg,k)]; f=P(fa)
    if tip-dt.timedelta(hours=6)<=f<=tip-dt.timedelta(minutes=30): snap[t]=dict(s=s,gk=k,g=tip.isoformat(),ya=ya,na=na)
print('markets',len(snap),'games',len({v['gk'] for v in snap.values()}),'unmatched',sorted(unmatched))
res=json.load(open(CACHE)) if os.path.exists(CACHE) else {}
todo=sorted(t for t in snap if t not in res)
for i in range(0,len(todo),100):
    u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(todo[i:i+100]); j=None
    for k in range(4):
        try: j=json.load(urllib.request.urlopen(u,timeout=30)); break
        except Exception: time.sleep(2+3*k)
    for m in (j or {}).get('markets',[]): res[m['ticker']]=[m.get('result'),m.get('settlement_value_dollars'),m.get('status')]
    time.sleep(0.25)
json.dump(res,open(CACHE,'w'))
def fee(p,C): return math.ceil(round(0.07*C*p*(1-p)*100,6))/100/C
B=[('L1',0,.10),('L2',.10,.25),('M',.25,.75),('F2',.75,.90),('F3',.90,.95),('F4',.95,1.01)]
bk=lambda p: next(b for b,lo,hi in B if lo<=p<hi)
sides=[]; cnt={}
for t,r in snap.items():
    k=(res.get(t) or [None])[0]; cnt[k]=cnt.get(k,0)+1
    if k not in ('yes','no'): continue
    o=(r['ya']+r['na']-1) if (r['ya'] is not None and r['na'] is not None) else None
    for side,a in (('YES',r['ya']),('NO',r['na'])):
        if a is None or not (0.01<a<0.99): continue
        sides.append(dict(s=r['s'],sport='nba' if 'NBA' in r['s'] else 'nhl',side=side,a=a,b=bk(a),o=o,pay=1.0 if k==side.lower() else 0.0,g=r['g'],gk=r['gk']))
print('settle',cnt,'sides',len(sides))
def roi(xs,C=1): cst=sum(x['a']+fee(x['a'],C) for x in xs); return sum(x['pay']-x['a']-fee(x['a'],C) for x in xs)/cst
def boot(xs,stat):
    by={}
    for x in xs: by.setdefault(x['gk'],[]).append(x)
    games=sorted(by); random.seed(20261207); v=[]
    for _ in range(2000):
        smp=[x for gg in random.choices(games,k=len(games)) for x in by[gg]]
        try: v.append(stat(smp))
        except ZeroDivisionError: pass
    v.sort(); return round(v[int(.025*len(v))],4),round(v[int(.975*len(v))-1],4),len(games)
def cell(xs,lab):
    if len(xs)<30: return None
    lo,hi,ng=boot(xs,roi)
    ds=sorted(x['g'] for x in xs); mid=ds[len(ds)//2]; h1=[x for x in xs if x['g']<mid]; h2=[x for x in xs if x['g']>=mid]
    d=dict(cell=lab,n=len(xs),games=ng,roi1=round(roi(xs),4),roi100=round(roi(xs,100),4),lo=lo,hi=hi,h1=round(roi(h1),4) if h1 else None,h2=round(roi(h2),4) if h2 else None,hit_minus_ask=round(sum(x['pay']-x['a'] for x in xs)/len(xs),4))
    d['conf']='high' if lo>0 and d['n']>=200 and ng>=40 and (d['h1'] or 0)>0 and (d['h2'] or 0)>0 else ('medium' if lo>0 and ng>=25 else 'low')
    return d
prim=cell([x for x in sides if x['side']=='NO' and x['a']>=.75],'H19a primary NO ask>=.75 pooled')
cells=[]
for sp in ('nba','nhl'):
    for side in ('YES','NO'):
        for b,_,_ in B:
            d=cell([x for x in sides if x['sport']==sp and x['side']==side and x['b']==b],f'{sp} {side} {b}')
            if d: cells.append(d)
pool=[x for x in sides if .25<=x['a']<.99 and x['o'] is not None]
W=[x for x in pool if x['o']>=.04-1e-9]; N=[x for x in pool if x['o']<=.02+1e-9]
dW=cell(W,'H19b wide o>=.04'); dN=cell(N,'H19b narrow o<=.02')
def contrast(xs):
    w=[x for x in xs if x['o']>=.04-1e-9]; n=[x for x in xs if x['o']<=.02+1e-9]; return roi(w)-roi(n)
WN=W+N; clo,chi,cg=boot(WN,contrast)
h19b=dict(wide=dW,narrow=dN,diff=round(roi(W)-roi(N),4),diff_lo=clo,diff_hi=chi,games=cg,mid_excluded=len(pool)-len(WN))
for lab,f in (('F2-F4 only',lambda x:x['a']>=.75),('M only',lambda x:x['a']<.75)):
    w=[x for x in W if f(x)]; n=[x for x in N if f(x)]
    h19b[lab]=dict(wide=cell(w,'w'),narrow=cell(n,'n'))
json.dump(dict(primary=prim,cells=cells,h19b=h19b,counts=cnt,n_sides=len(sides),unmatched=sorted(unmatched)),open(OUT,'w'),indent=1)
print('PRIMARY',prim)
for d in cells: print(d)
print('H19b',json.dumps(h19b))
