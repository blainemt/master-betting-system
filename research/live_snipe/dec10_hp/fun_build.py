"""Dec 10 2026 'for fun' 250x/500x/1000x Kalshi ticket candidates. BUILD ONLY: public GETs, no RFQ, no orders."""
import json,urllib.request,math,collections,re,sys
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
now=datetime.now(PT)
pool=json.load(open('fw_pool.json'))['legs']
dec=json.load(open('placed_DEC10B.json'))['legs']; DEC={l['ticker'] for l in dec}; DECPL={(l['game'],l['ticker'].rsplit('-',2)[1]) for l in dec}
# start times
START={}
sb=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261210')
ab={'NY':'NYK','GS':'GSW','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS'}
for e in sb['events']:
    c=e['competitions'][0]['competitors']; t=[ab.get(x['team']['abbreviation'],x['team']['abbreviation']) for x in c]
    START[frozenset(t)]=(datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(PT),e['status']['type']['name'],e['shortName'])
def gstart(g):
    for k,v in START.items():
        if all(t in g for t in k) and sum(len(t) for t in k)==len(g): return v
    return None
# fresh injuries (any listed status)
INJ={}
for t in J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries').get('injuries',[]):
    for i in t.get('injuries',[]): INJ[re.sub(r'[^a-z ]','',i['athlete']['displayName'].lower().replace(' jr.','').replace(' iii','').replace(' ii','')).strip()]=i.get('status')
def injured(sub):
    n=re.sub(r'[^a-z ]','',sub.split(':')[0].lower().replace(' jr.','').replace(' iii','').replace(' ii','')).strip()
    return INJ.get(n)
# refresh prices per event
evs=sorted({l['ev'] for l in pool}); MK={}
for ev in evs:
    cur=None
    while True:
        j=J(f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={ev}&limit=200'+(f'&cursor={cur}' if cur else ''))
        for m in j['markets']: MK[m['ticker']]=m
        cur=j.get('cursor')
        if not cur: break
drops=collections.Counter(); cand=[]
for l in pool:
    m=MK.get(l['t'])
    if not m: drops['no market']+=1; continue
    if m.get('status') not in ('active','open'): drops['status '+str(m.get('status'))]+=1; continue
    a=float(m['yes_ask_dollars'] if l['side']=='yes' else m['no_ask_dollars']); b=float(m['yes_bid_dollars'] if l['side']=='yes' else m['no_bid_dollars'])
    gs=gstart(l['game'])
    if not gs: drops['no start time']+=1; continue
    mins=(gs[0]-now).total_seconds()/60
    if gs[1]!='STATUS_SCHEDULED' or mins<3: drops['started/<3min']+=1; continue
    if mins<MIN_MIN if (MIN_MIN:=float(sys.argv[1]) if len(sys.argv)>1 else 25) else False: drops['tips <%dmin (too soon to quote)'%MIN_MIN]+=1; continue
    if a<0.85 or a>=0.95: drops['ask outside [0.85,0.95)']+=1; continue
    if a-b>0.05: drops['spread>0.05']+=1; continue
    if l['pre'] is None or not str(l['src']).startswith('model'): drops['no model p']+=1; continue
    if l['pre']<a-0.03: drops['model veto pre<ask-0.03']+=1; continue
    if l['pre']>=a+0.05: drops['model gap pre>=ask+0.05']+=1; continue
    st=injured(l['sub'])
    if st: drops['injury listed (%s)'%st]+=1; continue
    if l['t'] in DEC: drops['in DEC10B']+=1; continue
    cand.append(dict(l,ask_fresh=a,bid_fresh=b,ask_pool=l['ask'],start=gs[0].strftime('%-I:%M %p PT'),game_name=gs[2]))
print('now',now.isoformat(timespec='seconds'),'cands',len(cand),dict(drops))
json.dump(dict(ts=now.isoformat(timespec='seconds'),drops=dict(drops),cands=cand),open('fun_candidates.json','w'),indent=1)
print(collections.Counter(c['game'] for c in cand)); print(collections.Counter(round(c['ask_fresh'],2) for c in cand))
