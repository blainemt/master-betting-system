import sqlite3, re, json, unicodedata, bisect, math, datetime as dt, random, urllib.request, time, os
# H10b forward scoring (prereg_2026-12-02_H10b_forward_dnp_ask.md). Run on/after Dec 16 2026 PT.
SRC='/workspace/master-betting/data/edge_watch/news_watch.db'
DB='/workspace/scratch/market_scout_h10b/nw.db'
os.makedirs(os.path.dirname(DB),exist_ok=True)
if not os.path.exists(DB):
    s=sqlite3.connect('file:'+SRC+'?mode=ro',uri=True); d=sqlite3.connect(DB); s.backup(d); d.close(); s.close()
c=sqlite3.connect('file:'+DB+'?mode=ro',uri=True)
PROPS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA','KXNHLGOAL','KXNHLPTS')
CUT='2026-12-02T16:00'
def norm(s):
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower(); return re.sub(r'[^a-z]','',s)
P=lambda s: dt.datetime.fromisoformat(s.replace('Z','+00:00'))
ET=dt.timezone(dt.timedelta(hours=-5))
MON={m:i+1 for i,m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def gdate(ev):
    m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})',ev); return dt.date(2000+int(m[1]),MON[m[2]],int(m[3])) if m else None
polls=sorted(P(a) for (a,) in c.execute("select at from poll where kind='kalshi'"))
mk={}
for t,ev,s,sub in c.execute("select ticker,event_ticker,series,max(subtitle) from quote where series in (%s) group by ticker"%','.join('?'*len(PROPS)),PROPS):
    if not sub or ':' not in sub: continue
    mk.setdefault(norm(sub.split(':')[0]),[]).append((t,ev,s,gdate(ev)))
news=c.execute("select sport,player,first_seen from news where status='Out' and first_seen>? order by first_seen",(CUT,)).fetchall()
seen=set(); events=[]
for sp,pl,fs in news:
    f=P(fs); d=f.astimezone(ET).date(); k=(norm(pl),d)
    if k in seen: continue
    seen.add(k)
    cands=[x for x in mk.get(norm(pl),[]) if x[3] and d<=x[3]<=d+dt.timedelta(days=1)]
    if not cands: continue
    g=min(x[3] for x in cands); events.append(dict(sport=sp,player=pl,fs=fs,f=f,mk=[x for x in cands if x[3]==g]))
def fee(p,C): return math.ceil(round(0.07*C*p*(1-p)*100,6))/100/C
ok=lambda a: a is not None and 0.01<a<0.99
rows=[]; nq=0
for ei,e in enumerate(events):
    pi=bisect.bisect_left(polls,e['f'])
    if pi>=len(polls): continue
    p0=polls[pi]
    for t,ev,s,g in e['mk']:
        qs=[(P(a),yb,ya,nb,na) for a,yb,ya,nb,na in c.execute("select fetched_at,yes_bid,yes_ask,no_bid,no_ask from quote where ticker=? order by fetched_at",(t,))]
        pre=[q for q in qs if q[0]<e['f'] and q[1] is not None and q[2] is not None]
        at=[q for q in qs if q[0]<=p0+dt.timedelta(seconds=30)]
        if not pre or not at: continue
        nq+=1; m0=(pre[-1][1]+pre[-1][2])/2; q=at[-1]; ya,na=q[2],q[4]
        for side,a,bar in (('Y',ya,m0-0.01),('N',na,(1-m0)-0.01)):
            if ok(a) and a+fee(a,1)<=bar+1e-9:
                rows.append(dict(ev=ei,sport=e['sport'],player=e['player'],fs=e['fs'],ticker=t,series=s,side=side,ask=a,m0=m0,qtime=q[0].isoformat()))
res={}
tick=sorted({r['ticker'] for r in rows})
for i in range(0,len(tick),100):
    u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(tick[i:i+100])
    j={'markets':[]}
    for _ in range(3):
        try: j=json.load(urllib.request.urlopen(u,timeout=30)); break
        except Exception: time.sleep(2)
    for m in j.get('markets',[]): res[m['ticker']]=(m.get('result'),m.get('settlement_value_dollars') or m.get('settlement_value'))
S=[]
for r in rows:
    rs=res.get(r['ticker'])
    if not rs or rs[0] not in ('yes','no','scalar'): r['unsettled']=True; continue
    yv=1.0 if rs[0]=='yes' else 0.0 if rs[0]=='no' else float(rs[1])
    pay=yv if r['side']=='Y' else 1-yv
    for C in (1,100): r['cost%d'%C]=r['ask']+fee(r['ask'],C); r['pnl%d'%C]=pay-r['cost%d'%C]
    r['pay']=pay; S.append(r)
out=dict(scored_at=dt.datetime.now(dt.timezone.utc).isoformat(),news_out_items=len(news),player_events_with_markets=len(events),markets_with_quotes=nq,qualifying_rows=len(rows),qualifying_player_events=len({r['ev'] for r in rows}),settled=len(S),
         max_news_first_seen=news[-1][2] if news else None,rows=rows)
def roi(xs,k): return sum(r['pnl'+k] for r in xs)/sum(r['cost'+k] for r in xs)
if S:
    evs=sorted({r['ev'] for r in S}); by={}
    for r in S: by.setdefault(r['ev'],[]).append(r)
    random.seed(20261216); bs=sorted(roi([r for e in random.choices(evs,k=len(evs)) for r in by[e]],'1') for _ in range(2000))
    out.update(roi_c1=roi(S,'1'),roi_c100=roi(S,'100'),ci95=[bs[50],bs[1949]],Y_n=sum(r['side']=='Y' for r in S),N_n=sum(r['side']=='N' for r in S))
json.dump(out,open('/workspace/master-betting/research/market_scout/H10b_forward_results_2026-12-16.json','w'),default=str,indent=1)
print({k:v for k,v in out.items() if k!='rows'})
# coverage: quote rows per day for prop series
print(c.execute("select substr(fetched_at,1,10),count(*) from quote where series in (%s) and fetched_at>? group by 1"%','.join('?'*len(PROPS)),PROPS+(CUT,)).fetchall())
