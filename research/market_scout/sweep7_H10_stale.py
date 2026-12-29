import sqlite3, re, json, unicodedata, bisect, math, datetime as dt, random, urllib.request, time, sys
DB='/workspace/scratch/market_scout_2026-12-02/nw.db'
c=sqlite3.connect('file:'+DB+'?mode=ro',uri=True)
PROPS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA','KXNHLGOAL','KXNHLPTS')
def norm(s):
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z]','',s)
P=lambda s: dt.datetime.fromisoformat(s.replace('Z','+00:00'))
ET=dt.timezone(dt.timedelta(hours=-5))
MON={m:i+1 for i,m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def gdate(ev):
    m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})',ev); 
    return dt.date(2000+int(m[1]),MON[m[2]],int(m[3])) if m else None
polls=sorted(P(a) for (a,) in c.execute("select at from poll where kind='kalshi'"))
# markets index: player-> tickers
mk={}
for t,ev,s,sub in c.execute("select ticker,event_ticker,series,max(subtitle) from quote where series in (%s) group by ticker"%','.join('?'*len(PROPS)),PROPS):
    if not sub or ':' not in sub: continue
    mk.setdefault(norm(sub.split(':')[0]),[]).append((t,ev,s,gdate(ev)))
news=c.execute("select sport,player,first_seen from news where status='Out' and first_seen>'2026-11-14T20:00' order by first_seen").fetchall()
seen=set(); events=[]
for sp,pl,fs in news:
    f=P(fs); d=f.astimezone(ET).date(); k=(norm(pl),d)
    if k in seen: continue
    seen.add(k)
    cands=[x for x in mk.get(norm(pl),[]) if x[3] and d<=x[3]<=d+dt.timedelta(days=1)]
    if not cands: continue
    g=min(x[3] for x in cands)
    events.append(dict(sport=sp,player=pl,fs=fs,f=f,mk=[x for x in cands if x[3]==g]))
rows=[]
for ei,e in enumerate(events):
    pi=bisect.bisect_left(polls,e['f']); 
    if pi>=len(polls): continue
    p0=polls[pi]
    for t,ev,s,g in e['mk']:
        qs=[(P(a),yb,ya,nb,na) for a,yb,ya,nb,na in c.execute("select fetched_at,yes_bid,yes_ask,no_bid,no_ask from quote where ticker=? order by fetched_at",(t,))]
        pre=[q for q in qs if q[0]<e['f']]
        if not pre: continue
        last=pre[-1]; at0=[q for q in qs if q[0]<=p0+dt.timedelta(seconds=30)][-1]
        r=dict(ev=ei,sport=e['sport'],player=e['player'],fs=e['fs'],ticker=t,series=s,pre_ya=last[2],pre_yb=last[1],
               s_yb=at0[1],s_na=at0[4],s_time=at0[0].isoformat())
        r['kalshi_led']= last[2] is not None and last[2]<=0.03
        if last[1] is not None and last[1]>=0.03:
            post=[q for q in qs if q[0]>=e['f'] and q[1] is not None and q[1]<0.03]
            r['lag_min']= (post[0][0]-e['f']).total_seconds()/60 if post else None
        rows.append(r)
# settlement
tick=sorted({r['ticker'] for r in rows}); res={}
for i in range(0,len(tick),100):
    u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(tick[i:i+100])
    for _ in range(3):
        try:
            j=json.load(urllib.request.urlopen(u,timeout=30)); break
        except Exception as ex: time.sleep(2); j={'markets':[]}
    for m in j.get('markets',[]): res[m['ticker']]=(m.get('result'),m.get('settlement_value_dollars') or m.get('settlement_value'),m.get('status'))
    time.sleep(0.3)
def fee(p,C): return math.ceil(round(0.07*C*p*(1-p)*100,6))/100/C
for r in rows:
    rs=res.get(r['ticker']); r['result']=rs
    if r['s_yb'] is not None and r['s_yb']>=0.03 and r['s_na'] is not None and r['s_na']<0.99 and rs and rs[0] in ('yes','no','scalar'):
        pay=1.0 if rs[0]=='no' else 0.0
        if rs[0]=='scalar': pay=1-float(rs[1])
        r['sv']=float(rs[1]) if rs[1] not in (None,'') else None
        na=r['s_na']; r['S']=dict(na=na,pay=pay,pnl1=pay-na-fee(na,1),pnl100=pay-na-fee(na,100),cost1=na+fee(na,1),cost100=na+fee(na,100))
json.dump(dict(n_events=len(events),rows=rows),open('/workspace/master-betting/research/market_scout/sweep7_H10_results.json','w'),default=str,indent=0)
# summary
from statistics import median
print('player-events with markets',len(events),'markets',len(rows))
led=[r for r in rows if r['kalshi_led']]; print('M0 kalshi-led',len(led),'/',len(rows))
lag=[r for r in rows if 'lag_min' in r]; rep=[r['lag_min'] for r in lag if r['lag_min'] is not None]
print('M1 open-at-news',len(lag),'repriced',len(rep),'median lag min',median(rep) if rep else None, 'never',len(lag)-len(rep))
print('result counts',{k:sum(1 for r in rows if (r['result'] or [None])[0]==k) for k in ('yes','no','',None)})
S=[r for r in rows if 'S' in r]
def summ(xs,lab):
    if not xs: print(lab,'n=0'); return
    evs=sorted({r['ev'] for r in xs})
    def roi(sel,key):
        c_=sum(r['S']['cost'+key] for r in sel); return sum(r['S']['pnl'+key] for r in sel)/c_
    random.seed(20261202); bs=[]
    by={}; [by.setdefault(r['ev'],[]).append(r) for r in xs]
    for _ in range(2000):
        sel=[r for e in random.choices(evs,k=len(evs)) for r in by[e]]; bs.append(roi(sel,'1'))
    bs.sort(); h=len(evs)//2
    a=[r for r in xs if r['ev'] in evs[:h]]; b=[r for r in xs if r['ev'] in evs[h:]]
    print(lab,'n mk',len(xs),'n ev',len(evs),'ROI C1 %.3f C100 %.3f CI95 [%.3f,%.3f] halves %.3f/%.3f hit %.2f mean na %.3f'%(roi(xs,'1'),roi(xs,'100'),bs[50],bs[1949],roi(a,'1') if a else float('nan'),roi(b,'1') if b else float('nan'),sum(r['S']['pay'] for r in xs)/len(xs),sum(r['S']['na'] for r in xs)/len(xs)))
summ(S,'S all')
for sp in ('nba','nhl'): summ([r for r in S if r['sport']==sp],'S '+sp)
for s in PROPS: summ([r for r in S if r['series']==s],'S '+s)
lost=[r for r in S if r['S']['pay']==0][:8]
for r in lost: print('LOSS',r['player'],r['ticker'],r['fs'],r['S']['na'],r['s_time'])

# scalar diagnostics: settlement value vs pre-news mid and vs S-time mid
sc=[r for r in S if r['result'][0]=='scalar']
print('scalar n',len(sc),'events',len({r['ev'] for r in sc}))
def mid(b,a): return None if b is None or a is None else (b+a)/2
d1=[r['sv']-mid(r['pre_yb'],r['pre_ya']) for r in sc if mid(r['pre_yb'],r['pre_ya']) is not None]
d2=[r['sv']-(1-r['s_na']+r['s_yb'])/2 for r in sc]
print('sv - premid median %.3f  mean %.3f ; sv - S-time mid median %.3f mean %.3f'%(median(d1),sum(d1)/len(d1),median(d2),sum(d2)/len(d2)))
summ(sc,'S scalar-only'); summ([r for r in S if r['result'][0]!='scalar'],'S played(yes/no)')
