# Oct 31: build Slip C legs (12 NBA YES floors), fresh injury gate, pregame check, live Kalshi asks.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,sys
from datetime import datetime,timezone
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT)
from engine import injury_gate, leg_floor
D=ROOT+'/research/live_snipe/oct31/k12'
P=json.load(open(ROOT+'/research/picks_today/pool_2026-10-31.json'))
WANT=[('Jrue Holiday','assists',1.5),('Ryan Rollins','assists',1.5),('Dyson Daniels','assists',1.5),('Stephon Castle','rebounds',1.5),('Ace Bailey','rebounds',1.5),('Amen Thompson','assists',1.5),('Cameron Boozer','rebounds',3.5),('Nickeil Alexander-Walker','threes',0.5),('Dylan Harper','assists',1.5),('Jaime Jaquez Jr.','rebounds',1.5),('Precious Achiuwa','rebounds',3.5),('Tyrese Maxey','threes',0.5)]
now=datetime.now(timezone.utc)
K=[r for r in P['rows'] if r.get('kalshi_ticker') and r['selection']=='over']
def find(n,m,l):
    c=[r for r in K if r['player']==n and m in r['market'] and abs(r['line']-l)<1e-6]; return c[0] if c else None
chosen=[find(*w) for w in WANT]
assert all(chosen), [w for w,c in zip(WANT,chosen) if not c]
gate=injury_gate.load(now)
kept=gate.filter([dict(r) for r in K])
keptkey={(r['player'],r['market'],r['line']) for r in kept}
out=[];info=[]
s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(r['kalshi_ticker'] for r in K)+'&limit=200'); Q={m['ticker']:m for m in j.get('markets',[])}
def leg(r):
    m=Q.get(r['kalshi_ticker'],{})
    return dict(player=r['player'],team=r['team'],game=r['game_name'],strike=r['strike'],ticker=r['kalshi_ticker'],event=m.get('event_ticker'),side='yes',p=r['honest_prob'],start_utc=r['start_utc'],status=m.get('status'),ask_now=float(m.get('yes_ask_dollars') or 0),inj_ok=(r['player'],r['market'],r['line']) in keptkey,pregame=datetime.fromisoformat(r['start_utc'])>now)
L=[leg(r) for r in chosen]
for x in L: print(x['player'],x['team'],x['strike'],round(x['p'],3),x['ask_now'],x['status'],'inj_ok' if x['inj_ok'] else 'INJ!','pre' if x['pregame'] else 'STARTED')
used={x['player'] for x in L}
alts=[leg(r) for r in sorted(K,key=lambda r:-r['honest_prob']) if r['honest_prob']>=0.85 and r['player'] not in used]
print('alts:',[(a['player'],a['strike'],round(a['p'],3),a['ask_now'],a['inj_ok']) for a in alts[:10]])
json.dump(dict(legs=L,alts=alts,at=now.isoformat()),open(D+'/prep.json','w'),indent=1,default=str)
print('leg_floor attrs',[a for a in dir(leg_floor) if not a.startswith('_')])
