# Nov 1 TD combo candidates: KXNFLTD 1+ markets, live bid/ask, fresh ESPN injuries, pregame. Prob = market mid (no TD model of ours).
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,sys,re
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT); from models.harness import norm_name; from models.v2 import runtime
now=datetime.now(timezone.utc)
INJ={}
for t in json.load(open('inj.json'))['injuries']:
    for i in t['injuries']: INJ[norm_name(i['athlete']['displayName'])]=i.get('status')
G={}
for f in ['sb_20261101.json','sb_20261102.json']:
    for e in json.load(open(f))['events']:
        c=e['competitions'][0]; tm={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
        G[tm['away']+tm['home']]=dict(start=e['date'],short=e['shortName'],status=e['status']['type']['name'],wx=(e.get('weather') or {}).get('displayValue',''),spread=(c.get('odds') or [{}])[0].get('details'))
M=[];cur=None
while True:
    st,j=req('GET','/trade-api/v2/markets?series_ticker=KXNFLTD&status=open&limit=1000'+(f'&cursor={cur}' if cur else '')); ms=j.get('markets',[]); M+=ms; cur=j.get('cursor')
    if not cur or not ms: break
pl={}
for date in ['2026-11-01','2026-11-02']:
    for k,v in (runtime._load('nfl',date) or {}).get('players',{}).items(): pl[k]=v
out=[]
for m in M:
    t=re.match(r'^(.*): (\d+)\+ touchdowns',m['title'])
    if not t or t.group(2)!='1': continue
    teams=m['event_ticker'].split('-')[1][7:].replace('WAS','WSH').replace('JAC','JAX')
    teams=teams.replace('LAR','XX').replace('LA','LAR').replace('XX','LAR').replace('LARC','LAC')
    g=G.get(teams)
    if not g: continue
    st=datetime.fromisoformat(g['start'].replace('Z','+00:00'))
    if st<=now+timedelta(minutes=15) or g['status']!='STATUS_SCHEDULED': continue
    name=t.group(1); nk=norm_name(name); inj=INJ.get(nk)
    if inj and inj!='Active': continue
    ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0)
    if ya<0.25: continue
    team=m['ticker'].split('-')[2][:3]
    p=pl.get(nk,{}); mk=p.get('markets',{})
    out.append(dict(game=g['short'],start_utc=st.isoformat(),player=name,team=(p.get('team') or team),ticker=m['ticker'],event=m['event_ticker'],leg='1+ TD (anytime)',side='yes',price=ya,bid=yb,p=round((ya+yb)/2 if yb>0 else ya-0.02,4),inj=inj,rush_mean=(mk.get('player_rush_yds') or {}).get('mean'),rec_mean=(mk.get('player_reception_yds') or {}).get('mean'),wx=g['wx'],spread=g['spread']))
out.sort(key=lambda c:-c['p'])
json.dump(out,open('td_cands.json','w'),indent=1)
for c in out[:30]: print(f"{c['player']:24s} {c['team']:4s} {c['game']:10s} ask {c['price']:.2f} bid {c['bid']:.2f} inj {c['inj']} rush {c['rush_mean']} rec {c['rec_mean']} {c['wx'][:15]} {c['spread']}")
