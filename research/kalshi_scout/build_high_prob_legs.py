import json,re,collections,requests,datetime as dt
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
raw=json.load(open('/tmp/markets_raw.json')); ms=raw['markets']
evs={x['event_ticker']:x for x in json.load(open('/tmp/open_events.json'))}
now=dt.datetime.now(dt.timezone.utc)
ESPN={'NBA':('basketball','nba',{}),'NHL':('hockey','nhl',{}),'NCAAMB':('basketball','mens-college-basketball',{'groups':'50','limit':'500'}),
 'NCAAWB':('basketball','womens-college-basketball',{'groups':'50','limit':'500'}),'NFL':('football','nfl',{})}
sched={}  # sport -> list of (datetime,state,set(abbrs),away,home,name)
for sp,(a,b,extra) in ESPN.items():
    L=[]
    for ds in ('20261202','20261203','20261204'):
        try:
            r=requests.get(f'https://site.api.espn.com/apis/site/v2/sports/{a}/{b}/scoreboard',params={'dates':ds,**extra},timeout=30).json()
        except Exception as e: print('espn fail',sp,ds,e); continue
        for e in r.get('events',[]):
            c=e['competitions'][0]['competitors']
            home=[x for x in c if x['homeAway']=='home'][0]['team']['abbreviation']
            away=[x for x in c if x['homeAway']=='away'][0]['team']['abbreviation']
            L.append(dict(locs=[x['team']['location'] for x in c]+[x['team']['shortDisplayName'] for x in c],locs2=[(x['team']['location'],x['team']['abbreviation']) for x in c],start=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')),state=e['status']['type']['state'],away=away,home=home,name=e['shortName']))
    sched[sp]=L; print(sp,len(L),collections.Counter(x['state'] for x in L))
def sport_of(series):
    for p in ('NCAAMB','NCAAWB','NCAAWV','NBA','NHL','NFL'):
        if series.startswith('KX'+p): return p
    return None
ALIAS={'NBA':{'NO':'NOP','NY':'NYK','SA':'SAS','GS':'GSW','UTAH':'UTA','WSH':'WAS'}}
def norm(t):
    t=t.lower().replace('&','').replace('st.','state').replace("'",'')
    t=re.sub(r'\bst\b','state',t)
    t=re.sub(r'[^a-z0-9]','',t)
    AL={'northcarolinastate':'ncstate','tennesseemartin':'utmartin','nichollsstate':'nicholls','american':'americanuniversity','neworleans':'lsuneworleans','uscupstate':'southcarolinaupstate','eastern kentucky':'easternkentucky'}
    return AL.get(t,t)
def match_name(sp,title):
    if not title or ' vs ' not in title: return None
    a,b=[norm(x.split(':')[0]) for x in title.split(' vs ',1)]
    for g in sched.get(sp,[]):
        ls=[norm(x) for x in g['locs']]
        la=[norm(x[0]) for x in g['locs2']]
        if (a in la and b in la) and a!=b: return g
    return None
def match(sp,suffix):
    s=suffix[7:]  # after date 26DEC02
    for g in sched.get(sp,[]):
        for a in {g['away'],ALIAS.get(sp,{}).get(g['away'],g['away'])}:
            for h in {g['home'],ALIAS.get(sp,{}).get(g['home'],g['home'])}:
                if s==a+h: return g
    return None
PROPRE=re.compile(r'(PTS|REB|AST|3PT|PRA|STL|BLK|STOCK|2D|3D|GOAL|SOG|SAVE|ASSIST|TD|REC|YDS|ATT|COMP|INT|SACK|FG|ESCALATOR|LADDER|FFPTS|LEADER|F10G|RACE|FIRSTGOAL|FIRSTTD)')
def mtype(series):
    s=series[2:]
    s=re.sub(r'^(NCAAMB|NCAAWB|NCAAWV|NBA|NHL|NFL)','',s)
    prot=s.endswith('PROT')
    if prot: s=s[:-4]
    per=re.match(r'^(1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P)',s); period=per.group(1) if per else None
    s2=s[len(period):] if period else s
    if s2 in('GAME','MATCH','') : t='moneyline' if s2 else 'period_winner'
    elif s2=='SPREAD': t='spread'
    elif s2 in('TOTAL','TOTALPRECISE'): t='total'
    elif s2=='TEAMTOTAL': t='team_total'
    elif s2 in('WINMARGIN','OT','BTTS','ADVANCE','SCORE','FTTS','CORNERS'): t='other_game_market'
    elif PROPRE.search(s2): t='player_prop'
    else: t='other_game_market'
    return t,period,prot,s2
def f(m,k):
    try:
        v=m.get(k); return float(v) if v not in (None,'') else None
    except: return None
legs=[];unver=[];stats=collections.Counter()
for m in ms:
    et=m['event_ticker']; series=et.split('-')[0]; gk=et.split('-')[1]
    sp=sport_of(series); 
    ya,yb,na,nb=f(m,'yes_ask_dollars'),f(m,'yes_bid_dollars'),f(m,'no_ask_dollars'),f(m,'no_bid_dollars')
    yas,nas=f(m,'yes_ask_size_fp'),f(m,'yes_bid_size_fp')  # NO ask size = YES bid size
    if m.get('status')!='active': stats['not_active']+=1; continue
    mt,period,prot,s2=mtype(series)
    sides=[]
    if ya is not None and .80<=ya<=.97: sides.append(('YES',ya,yb,yas,na))
    # NO ask: verify against 1 - yes_bid
    nask = na
    if yb is not None and yb>0:
        calc=round(1-yb,4)
        if nask is None or abs(nask-calc)>0.0051: stats['no_ask_mismatch']+=1; nask=calc if nask is None else nask
    if nask is not None and .80<=nask<=.97: sides.append(('NO',nask,nb,nas,None))
    if not sides: continue
    info=evs.get(et,{})
    g=(match(sp,gk) or match_name(sp,info.get('title'))) if sp else None
    tip=None;src=None
    if g:
        if g['state']!='pre' or g['start']<=now: stats['tipped_excluded']+=1; continue
        tip=g['start'];src='ESPN scoreboard'
    for side,ask,bid,size,_ in sides:
        sp_c=None if bid is None else round(ask-bid,4)
        rec=dict(ticker=m['ticker'],event_ticker=et,game_key=[sp or series.replace('KX','').split('-')[0], gk],sport=sp or 'OTHER',series=series,
          market_type=mt,period=period,protected=prot,title=m.get('title'),subtitle=(m.get('yes_sub_title') if side=='YES' else m.get('no_sub_title')),
          yes_sub_title=m.get('yes_sub_title'),no_sub_title=m.get('no_sub_title'),event_title=info.get('title'),side=side,
          ask=ask,bid=bid,spread=sp_c,spread_cents=None if sp_c is None else round(sp_c*100),tight=(sp_c is not None and bid is not None and bid>0 and sp_c<=0.0201),
          ask_size=size,volume=f(m,'volume_fp'),volume_24h=f(m,'volume_24h_fp'),open_interest=f(m,'open_interest_fp'),liquidity=f(m,'liquidity_dollars'),
          tip_time_pt=tip.astimezone(PT).isoformat() if tip else None,minutes_to_tip=round((tip-now).total_seconds()/60,1) if tip else None,tip_source=src,
          kalshi_expected_end_pt=(dt.datetime.fromisoformat(m['occurrence_datetime'].replace('Z','+00:00')).astimezone(PT).isoformat() if m.get('occurrence_datetime') else None),
          fetched_at=m['_fetched'])
        (legs if tip else unver).append(rec)
print(stats,len(legs),len(unver))
json.dump(dict(legs=legs,unver=unver,raw_fetch=raw['fetched_at']),open('/tmp/built.json','w'))
c=collections.Counter(l['sport'] for l in legs);print(c)
c=collections.Counter((l['sport']) for l in unver);print(c)
# unmatched game keys for known sports
um=collections.Counter()
for l in unver:
    if l['sport']!='OTHER': um[(l['sport'],l['game_key'][1])]+=1
print(len(um),list(um.items())[:40])
