"""Dec 10 3:52 PM Bet Placer: FUN tickets builder (fresh prices). pre>ask preferred, cap 6/game, unique legs across tickets."""
import json,urllib.request,collections,re,sys,math
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
now=datetime.now(PT); MINMIN=float(sys.argv[1]) if len(sys.argv)>1 else 3.5
pool=json.load(open('/workspace/master-betting/research/live_snipe/dec10_hp/fw_pool.json'))['legs']
DEC={json.dumps([l['ticker'],l['side']]) for l in json.load(open('/workspace/master-betting/research/live_snipe/dec10_hp/placed_DEC10B.json'))['legs']}
START={}
ab={'NY':'NYK','GS':'GSW','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS'}
for e in J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261210')['events']:
    t=[ab.get(x['team']['abbreviation'],x['team']['abbreviation']) for x in e['competitions'][0]['competitors']]
    START[frozenset(t)]=(datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(PT),e['status']['type']['name'],e['shortName'])
def gstart(g):
    for k,v in START.items():
        if all(t in g for t in k) and sum(len(t) for t in k)==len(g): return v
INJ={}
nm=lambda s: re.sub(r'[^a-z ]','',s.lower().replace(' jr.','').replace(' iii','').replace(' ii','')).strip()
for t in J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries').get('injuries',[]):
    for i in t.get('injuries',[]): INJ[nm(i['athlete']['displayName'])]=i.get('status')
MK={}
for ev in sorted({l['ev'] for l in pool if l['lg']=='nba'}):
    cur=None
    while True:
        j=J(f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={ev}&limit=200'+(f'&cursor={cur}' if cur else ''))
        for m in j['markets']: MK[m['ticker']]=m
        cur=j.get('cursor')
        if not cur: break
drops=collections.Counter(); C=[]
for l in pool:
    if l['lg']!='nba': drops['not nba']+=1; continue
    m=MK.get(l['t'])
    if not m or m.get('status') not in ('active','open'): drops['no/closed market']+=1; continue
    a=float(m['yes_ask_dollars'] if l['side']=='yes' else m['no_ask_dollars']); b=float(m['yes_bid_dollars'] if l['side']=='yes' else m['no_bid_dollars'])
    gs=gstart(l['game'])
    if not gs: drops['no start']+=1; continue
    mins=(gs[0]-now).total_seconds()/60
    if gs[1]!='STATUS_SCHEDULED' or mins<MINMIN or gs[0].strftime('%-I:%M %p')=='4:00': drops['started/<%dmin'%MINMIN]+=1; continue
    if a<0.85 or a>=0.95: drops['ask out of band']+=1; continue
    if a-b>0.05: drops['spread>0.05']+=1; continue
    if l['pre'] is None or not str(l['src']).startswith('model'): drops['unmodeled']+=1; continue
    if l['pre']<0.80: drops['model<0.80']+=1; continue
    if INJ.get(nm(l['sub'].split(':')[0])): drops['injury listed']+=1; continue
    if json.dumps([l['t'],l['side']]) in DEC: drops['on DEC10B']+=1; continue
    C.append(dict(l,ask=a,bid=b,ask_pool=l['ask'],start=gs[0].strftime('%-I:%M %p PT'),start_iso=gs[0].isoformat(),game_name=gs[2]))
print(now.strftime('%H:%M:%S'),'cands',len(C),dict(drops)); print(collections.Counter(c['game'] for c in C))
print('p>ask',sum(c['pre']>c['ask'] for c in C))
pl=lambda c: c['t'].rsplit('-',2)[1]
used=set(); out={}
for name,tgt in (('GB50',50),('GB100',100),('GB250',250),('GB500',500),('GB1000',1000)):
    for cap in range(6,14):
        sel=[];prod=1;pg=collections.Counter();pls=set()
        # p>ask legs first, then highest ask (fewest legs)... high ask = most hit chance
        for c in sorted(C,key=lambda c:(c['pre']<=c['ask'],-c['ask'],-(c['pre']-c['ask']))):
            if c['t'] in used or pg[c['game']]>=cap or pl(c) in pls: continue
            sel.append(c);pg[c['game']]+=1;pls.add(pl(c));prod/=c['ask']
            if prod>=tgt*1.08: break
        if prod>=tgt*1.08: break
    used|={c['t'] for c in sel}
    out[name]=dict(target=tgt,cap=cap,posted=prod,legs=sel)
    print(name,'legs',len(sel),'posted %.1f'%prod,'cap',cap,'p<=ask',sum(c['pre']<=c['ask'] for c in sel),dict(pg))
json.dump(dict(ts=now.isoformat(timespec='seconds'),drops=dict(drops),tickets=out),open('/workspace/gb_fun/gb_tickets_late.json','w'),indent=1)
