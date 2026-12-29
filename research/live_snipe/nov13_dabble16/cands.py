"""Nov 13 Dabble 2-slip candidates: live public Dabble board x production pmf (cal_blend_v1 platt, gate live=False -> SPECULATIVE)
x Kalshi same-threshold mid (market ref) x Dabble board two-sided no-vig. Read-only; no wager."""
import json, math, sys, collections
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True; sys.path.insert(0,'/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key
from research.codex_nov4_kalshi.score import calibrate
from research.codex_nov5_best_mix.sources import PROP
PROP=dict(PROP, KXNHLGOAL='player_goals')
PT=ZoneInfo('America/Los_Angeles'); R='/workspace/master-betting'; L=R+'/research/live_snipe/nov13_dabble16'; D='2026-11-13'
now=datetime.now(timezone.utc)
b=json.load(open(R+'/data/dabble_board/latest.json'))
cal=json.load(open(R+'/data/iteration/cal_blend_v1.json'))['platt']
pred={s:json.load(open(f'{R}/data/predictions/{s}_{D}.json')) for s in ('nba','nhl')}
pl={s:{key(p['display']):p for p in d['players'].values()} for s,d in pred.items()}
inj={}
for s in ('nba','nhl','nfl'):
    for t in json.load(open(f'{L}/espn_injuries_{s}.json'))['data'].get('injuries') or []:
        for i in t.get('injuries') or []:
            n=(i.get('athlete') or {}).get('displayName')
            if n: inj[(s,key(n))]=i.get('status') or ''
K={}
for m in json.load(open(L+'/markets_raw.json')):
    ser=m['ticker'].split('-')[0]
    if ser not in PROP or ':' not in (m.get('title') or ''): continue
    s='nba' if ser.startswith('KXNBA') else 'nhl' if ser.startswith('KXNHL') else 'nfl'
    yb=float(m.get('yes_bid_dollars') or 0); ya=float(m.get('yes_ask_dollars') or 0)
    if ya<=0 or ya-yb>0.08: continue
    K[(s,key(m['title'].split(':')[0]),PROP[ser],float(m['floor_strike']))]=((yb+ya)/2,m['ticker'],yb,ya)
STAT={'points':'player_points','rebounds':'player_rebounds','assists':'player_assists','threes':'player_threes','points_rebounds_assists':'player_points_rebounds_assists',
 'shots_on_goal':'player_shots_on_goal','goals':'player_goals','pass_yds':'player_pass_yds','rush_yds':'player_rush_yds','reception_yds':'player_reception_yds','receptions':'player_receptions'}
C=[]
for r in b['rows']:
    lg=r['league']; st=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))
    if st.astimezone(PT).date().isoformat()!=D or st<now+timedelta(minutes=20): continue
    mk=STAT.get(r['stat']); line=float(r['line'])
    p=pl.get(lg,{}).get(key(r['player']))
    po=pu=None
    if p and mk in p['markets'] and p['markets'][mk].get('pmf'):
        pmf=p['markets'][mk]['pmf']; raw=max(0.,min(1.,1-sum(pmf[:math.floor(line)+1])))
        po=calibrate(raw,cal['over|'+lg]); pu=calibrate(1-raw,cal['under|'+lg])
    k=K.get((lg,key(r['player']),mk,line))
    dn=None
    if r['over_price'] and r['under_price']:
        io,iu=1/r['over_price'],1/r['under_price']; dn=io/(io+iu)
    status=inj.get((lg,key(r['player'])),'') or ((p or {}).get('injury_status') or '')
    bad=str(status).lower() not in ('','active','probable','not listed','none')
    mins=bool(p) and lg=='nba' and (p.get('cold_start') or (p.get('projected_minutes_adjusted') or 0)<25)
    for side,mp,ok,dec in (('More',po,r['over'],r['over_price']),('Less',pu,r['under'],r['under_price'])):
        if not ok: continue
        kp=None if k is None else (k[0] if side=='More' else 1-k[0])
        C.append(dict(league=lg,game=r['game'],fixture_id=r['fixture_id'],start_utc=r['start_utc'],start_pt=st.astimezone(PT).strftime('%-I:%M %p PT'),player=r['player'],
            team=(p or {}).get('team'),stat=r['stat'],line=line,side=side,model_p=None if mp is None else round(mp,4),kalshi_mid_p=None if kp is None else round(kp,4),
            kalshi_ticker=None if k is None else k[1],kalshi_bid_ask=None if k is None else [k[2],k[3]],
            dabble_novig_p=None if dn is None else round(dn if side=='More' else 1-dn,4),board_decimal=dec,two_sided=bool(r['over'] and r['under']),
            injury=status,injury_flag=bad,minutes_flag=bool(mins),proj_min=(p or {}).get('projected_minutes_adjusted'),
            market_id=r['market_id'],selection_id=r['over_selection_id' if side=='More' else 'under_selection_id'],price_id=r['over_price_id' if side=='More' else 'under_price_id']))
json.dump(dict(built_at=datetime.now(PT).isoformat(),board_fetched_at=b['fetched_at'],cands=C),open(L+'/cands.json','w'),indent=1)
print(len(C),collections.Counter((c['league'],c['model_p'] is not None,c['kalshi_mid_p'] is not None) for c in C))
