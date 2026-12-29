"""Pull ALL open Kalshi half/quarter/period markets (NBA, NCAAMB, NCAAWB, NHL) for untipped games tonight (Dec 2 PT) + Dec 3 PT.
Public Kalshi API + ESPN scoreboard tip-time join. Read-only; no orders. Reuses matching logic of build_high_prob_legs.py."""
import json,re,time,collections,requests,datetime as dt
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); B="https://api.elections.kalshi.com/trade-api/v2"
S=requests.Session()
def get(path,params=None):
    for i in range(7):
        try: r=S.get(B+path,params=params,timeout=30)
        except Exception: time.sleep(1); continue
        if r.status_code==200: return r.json()
        time.sleep(1+i if r.status_code==429 else 0.5)
    raise Exception((path,r.status_code))
allser=json.load(open('/tmp/hp/series.json'))['series']
RX=re.compile(r'^KX(NBA|NCAAMB|NCAAWB|NHL)(1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P)(WINNER|SPREAD|TOTAL|TEAMTOTAL|BTTS)?$')
series={}
for x in allser:
    m=RX.match(x['ticker'])
    if m: series[x['ticker']]=x
print(len(series),'candidate series')
ESPN={'NBA':('basketball','nba',{}),'NHL':('hockey','nhl',{}),'NCAAMB':('basketball','mens-college-basketball',{'groups':'50','limit':'500'}),'NCAAWB':('basketball','womens-college-basketball',{'groups':'50','limit':'500'})}
sched={}
for sp,(a,b,ex) in ESPN.items():
    L=[]
    for ds in ('20261202','20261203','20261204'):
        r=requests.get(f'https://site.api.espn.com/apis/site/v2/sports/{a}/{b}/scoreboard',params={'dates':ds,**ex},timeout=30).json()
        for e in r.get('events',[]):
            c=e['competitions'][0]['competitors']
            L.append(dict(locs=[x['team']['location'] for x in c],start=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')),state=e['status']['type']['state'],
              away=[x for x in c if x['homeAway']=='away'][0]['team']['abbreviation'],home=[x for x in c if x['homeAway']=='home'][0]['team']['abbreviation']))
    sched[sp]=L; print(sp,len(L),collections.Counter(x['state'] for x in L))
ALIAS={'NBA':{'NO':'NOP','NY':'NYK','SA':'SAS','GS':'GSW','UTAH':'UTA','WSH':'WAS'}}
def norm(t):
    t=t.lower().replace('&','').replace('st.','state').replace("'",'');t=re.sub(r'\bst\b','state',t);t=re.sub(r'[^a-z0-9]','',t)
    return {'northcarolinastate':'ncstate','tennesseemartin':'utmartin','nichollsstate':'nicholls','american':'americanuniversity','neworleans':'lsuneworleans','uscupstate':'southcarolinaupstate'}.get(t,t)
def match_name(sp,title):
    if not title or ' vs ' not in title: return None
    a,b=[norm(x.split(':')[0]) for x in title.split(' vs ',1)]
    for g in sched[sp]:
        la=[norm(x) for x in g['locs']]
        if a in la and b in la and a!=b: return g
def match(sp,gk):
    s=gk[7:]
    for g in sched[sp]:
        for a in {g['away'],ALIAS.get(sp,{}).get(g['away'],g['away'])}:
            for h in {g['home'],ALIAS.get(sp,{}).get(g['home'],g['home'])}:
                if s==a+h: return g
def f(m,k):
    try: v=m.get(k); return float(v) if v not in (None,'') else None
    except: return None
now=dt.datetime.now(dt.timezone.utc); fetched=now.isoformat()
rows=[];unver=[];stats=collections.Counter();series_report={}
for s in sorted(series):
    mk=[];cur=None
    while True:
        p={'series_ticker':s,'status':'open','limit':1000}
        if cur:p['cursor']=cur
        d=get('/markets',p); mk+=d['markets']; cur=d.get('cursor')
        if not cur or not d['markets']:break
    ets={}
    if mk:
        cur=None
        while True:
            p={'series_ticker':s,'status':'open','limit':200}
            if cur:p['cursor']=cur
            d=get('/events',p)
            for e in d['events']: ets[e['event_ticker']]=e
            cur=d.get('cursor')
            if not cur or not d['events']:break
    series_report[s]=dict(title=series[s]['title'],open_markets=len(mk),open_events=len({m['event_ticker'] for m in mk}))
    m0=RX.match(s); sp,per,typ=m0.group(1),m0.group(2),m0.group(3)
    per={'1P':'P1','2P':'P2','3P':'P3'}.get(per,per)
    mt={'WINNER':'winner',None:'winner','SPREAD':'spread','TOTAL':'total','TEAMTOTAL':'team_total','BTTS':'btts'}[typ]
    for m in mk:
        et=m['event_ticker'];gk=et.split('-')[1]
        if m.get('status')!='active': stats['not_active']+=1; continue
        g=match(sp,gk) or match_name(sp,ets.get(et,{}).get('title'))
        tip=None
        if g:
            if g['state']!='pre' or g['start']<=now: stats['tipped_excluded']+=1; continue
            tip=g['start']
            if tip.astimezone(PT).date() not in (dt.date(2026,12,2),dt.date(2026,12,3)): stats['outside_window']+=1; continue
        elif not re.match(r'26DEC0[234]',gk): stats['other_date']+=1; continue
        ya,yb,na,nb=f(m,'yes_ask_dollars'),f(m,'yes_bid_dollars'),f(m,'no_ask_dollars'),f(m,'no_bid_dollars')
        yas,ybs=f(m,'yes_ask_size_fp'),f(m,'yes_bid_size_fp')
        # NO ask size = YES bid size; NO bid size = YES ask size
        if ya is None and yb is None: stats['no_quotes']+=1; 
        nask=na
        if yb is not None and yb>0:
            calc=round(1-yb,4)
            if nask is None or abs(nask-calc)>0.0051: stats['no_ask_mismatch']+=1; nask=calc
        elif nask is None and False: pass
        nbid=nb if nb is not None else (round(1-ya,4) if ya else None)
        for side,ask,bid,size in (('YES',ya,yb,yas),('NO',nask,nbid,ybs)):
            if ask is None or ask<=0 or ask>=1.0 and False: pass
            sp_c=None if (ask is None or bid is None) else round(ask-bid,4)
            tight=bool(sp_c is not None and bid and bid>0 and sp_c<=0.0201)
            has=ask is not None and ask>0
            rec=dict(ticker=m['ticker'],event_ticker=et,game_key=[sp,gk],sport=sp,series=s,period=per,market_type=mt,
              title=m.get('title'),event_title=ets.get(et,{}).get('title'),yes_sub_title=m.get('yes_sub_title'),no_sub_title=m.get('no_sub_title'),
              strike_type=m.get('strike_type'),floor_strike=m.get('floor_strike'),cap_strike=m.get('cap_strike'),
              side=side,side_label=m.get('yes_sub_title') if side=='YES' else m.get('no_sub_title'),ask=ask if has else None,bid=bid,spread=sp_c,
              spread_cents=None if sp_c is None else round(sp_c*100),ask_size=size,volume=f(m,'volume_fp'),volume_24h=f(m,'volume_24h_fp'),open_interest=f(m,'open_interest_fp'),
              has_ask=has,in_80_97=bool(has and 0.80<=ask<=0.97),tight=tight,
              tip_time_pt=tip.astimezone(PT).isoformat() if tip else None,minutes_to_tip=round((tip-now).total_seconds()/60,1) if tip else None,
              tonight_dec02_pt=(tip.astimezone(PT).date()==dt.date(2026,12,2)) if tip else None,
              tomorrow_dec03_pt=(tip.astimezone(PT).date()==dt.date(2026,12,3)) if tip else None,
              tip_source='ESPN scoreboard' if tip else None,fetched_at_pt=now.astimezone(PT).isoformat(),source='Kalshi public API /markets?series_ticker=&status=open')
            (rows if tip else unver).append(rec)
    time.sleep(0.05)
# settled history sampling (light: up to 3 pages x 1000)
for s in sorted(series):
    n=0;cur=None;truncated=False
    for pg in range(3):
        p={'series_ticker':s,'status':'settled','limit':1000}
        if cur:p['cursor']=cur
        d=get('/markets',p); n+=len(d['markets']); cur=d.get('cursor')
        if not cur or not d['markets']: break
    else: truncated=bool(cur)
    series_report[s]['settled_markets_sampled']=n; series_report[s]['settled_count_is_lower_bound']=bool(cur)
    time.sleep(0.05)
json.dump(dict(rows=rows,unver=unver,series_report=series_report,stats=dict(stats),fetched=fetched),open('/tmp/hp/built_half.json','w'))
print(stats,len(rows),len(unver))
