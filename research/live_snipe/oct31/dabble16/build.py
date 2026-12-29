# Oct 31 Dabble 16-pick Hedge (paper; Blaine places). Pool = research/picks_today/pool_2026-10-31.json (build_picks_20261031.py,
# injury gate + live board check). Per-pick multiplier = Dabble shield/boost tier inferred from the live board price on the SAME line
# (dabble_payouts.leg_tier). Dabble's public board exposes one line per player-stat; no alternate lines exist to shift.
import json, math, sys, unicodedata, itertools
from collections import Counter
from datetime import datetime, timezone, timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT)
import dabble_payouts as dp
PT=timezone(timedelta(hours=-7))
def norm(s): return ''.join(ch for ch in unicodedata.normalize('NFKD',str(s or '')) if not unicodedata.combining(ch)).lower().replace('.','').replace("'",'').strip()
B=json.load(open(ROOT+'/data/dabble_board/latest.json'))
board={(norm(r['player']),r['stat'],float(r['line'])):r for r in B['rows']}
SMAP={'player_assists':'assists','player_points':'points','player_rebounds':'rebounds','player_threes':'threes','player_shots_on_goal':'shots_on_goal',
 'player_points_rebounds_assists':'points_rebounds_assists','player_points_rebounds':'points_rebounds','player_points_assists':'points_assists','player_rebounds_assists':'rebounds_assists','player_assists_nhl':'assists'}
def amer(dec): return round((dec-1)*100) if dec>=2 else round(-100/(dec-1))
D=json.load(open(ROOT+'/research/picks_today/pool_2026-10-31.json'))
now=datetime.now(timezone.utc); P=[]
for r in D['rows']:
    if r['venue']!='Dabble': continue
    if datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))<=now+timedelta(minutes=10): continue
    stat=SMAP.get(r['market'].split(':')[-1]); b=board.get((norm(r['player']),stat,float(r['line'])))
    if not b: continue
    side=r['selection']; pr=b[side+'_price']; op=b[('under' if side=='over' else 'over')+'_price']
    if not pr or not op: continue
    t=dp.leg_tier(amer(pr),amer(op))
    m=t['multiplier']
    if m is None: continue
    mp=min(r['honest_prob'],r['cal_p'] or 1,r['model_prob'] or 1)
    sp=mp-.10 if (r['league']=='nba' and side=='under' and mp>=.85) else mp
    st=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00')).astimezone(PT)
    P.append(dict(league=r['league'],game=r['game_name'],start=st,player=r['player'].strip(),team=r['team'],stat=stat,side=side,line=r['line'],p=sp,mp=mp,honest=r['honest_prob'],mult=m,status=t['status'],price=amer(pr),opp=amer(op),event=r['event_id']))
P.sort(key=lambda x:-x['p'])
TEAM_ABBR={}
PTS=('points','points_rebounds_assists')
def valid(s):
    if len({r['player'] for r in s})<len(s): return False
    pt=[r['team'] for r in s if r['stat'] in PTS]
    if len(pt)!=len(set(pt)): return False
    nhl=[r['team'] for r in s if r['league']=='nhl' and r['side']=='under']
    if len(nhl)!=len(set(nhl)): return False          # no same-team NHL Less clusters
    if max(Counter(r['event'] for r in s).values())>3: return False
    if max(Counter(r['team'] for r in s).values())>2: return False
    return True
s=[]
for r in P:
    if r['mult']>1.0: continue                      # no boosted (longer-odds) legs
    if valid(s+[r]): s.append(r)
    if len(s)==16: break
def dist(ps):
    d=[1.0]
    for p in ps:
        n=[0.0]*(len(d)+1)
        for k,v in enumerate(d): n[k]+=v*(1-p); n[k+1]+=v*p
        d=n
    return d
LAD={10:.3,11:.7,12:2.1,13:5.6,14:14,15:175,16:7000}
ps=[r['p'] for r in s]; d=dist(ps); M=math.prod(r['mult'] for r in s)
ev=sum(d[k]*LAD.get(k,0) for k in range(17))*M
out=dict(generated_at=now.isoformat(),board_at=B['fetched_at'],legs=[{**r,'start':r['start'].strftime('%-I:%M %p')} for r in sorted(s,key=lambda r:(r['start'],-r['p']))],
 mult=M,payout16=7000*M,ladder={k:v*M for k,v in LAD.items()},p16=d[16],p15=d[15]+d[16],p14=sum(d[14:]),p12=sum(d[12:]),ev=ev,pool=len(P),
 tiers=Counter(r['mult'] for r in P))
json.dump(out,open(ROOT+'/research/live_snipe/oct31/dabble16/slip.json','w'),indent=1,default=str)
print('pool',len(P),Counter((r['league'],r['mult']) for r in P))
for r in out['legs']: print(r['start'],r['league'],r['game'],r['player'],r['team'],r['side'],r['line'],r['stat'],'%.1f'%(r['p']*100),r['mult'],r['price'],r['opp'])
print('M %.4f payout16 %.1f p16 %.5f p15 %.4f p14 %.4f p12 %.4f EV/$ %.3f'%(M,7000*M,d[16],out['p15'],out['p14'],out['p12'],ev))
print('top pool by p:'); [print(' %.3f'%r['p'],r['player'],r['team'],r['side'],r['line'],r['stat'],r['mult'],r['price']) for r in P[:40]]
