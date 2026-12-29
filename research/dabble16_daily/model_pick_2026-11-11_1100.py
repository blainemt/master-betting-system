"""Nov 11 Dabble 16: public Dabble board lines x production model pmf (cal_blend_v1) x Kalshi same-threshold mid as market ref.
Rule (Blaine t991u + overnight research): model >= market, model-market < 10pp, model >= 70% (prefer 75%+); avoid PRA; max 2/game, 1/player,
no same-team same-direction pair; NBA cold_start/proj<25 min and ESPN Out/Q/D/DTD excluded. Read-only; no wager."""
import json, math, re, sys, collections
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True; sys.path.insert(0,'/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key
from research.codex_nov4_kalshi.score import calibrate
from research.codex_nov5_best_mix.sources import PROP
PT=ZoneInfo('America/Los_Angeles'); R='/workspace/master-betting'; L=R+'/research/live_snipe/nov11_1100'
now=datetime.now(timezone.utc)
b=json.load(open(R+'/data/dabble_board/latest.json'))
cal=json.load(open(R+'/data/iteration/cal_blend_v1.json'))['platt']
pred={s:json.load(open(f'{R}/data/predictions/{s}_2026-11-11.json')) for s in ('nba','nhl')}
pl={s:{key(p['display']):p for p in d['players'].values()} for s,d in pred.items()}
inj={}
for s in ('nba','nhl'):
    for t in json.load(open(f'{L}/espn_injuries_{s}.json'))['data'].get('injuries') or []:
        for i in t.get('injuries') or []:
            n=(i.get('athlete') or {}).get('displayName')
            if n: inj[(s,key(n))]=i.get('status') or ''
# Kalshi same-threshold refs
K={}
for m in json.load(open(L+'/markets_raw.json')):
    ser=m['ticker'].split('-')[0]
    if ser not in PROP or ':' not in (m.get('title') or ''): continue
    s='nba' if ser.startswith('KXNBA') else 'nhl'
    yb=float(m.get('yes_bid_dollars') or 0); ya=float(m.get('yes_ask_dollars') or 0)
    if yb<=0 or ya<=0 or ya-yb>0.08: continue
    K[(s,key(m['title'].split(':')[0]),PROP[ser],float(m['floor_strike']))]=(yb+ya)/2
STAT={'points':'player_points','rebounds':'player_rebounds','assists':'player_assists','threes':'player_threes','points_rebounds_assists':'player_points_rebounds_assists','shots_on_goal':'player_shots_on_goal'}
C=[]
for r in b['rows']:
    lg=r['league']
    if lg not in pl: continue
    st=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))
    if st.astimezone(PT).date().isoformat()!='2026-11-11' or st<now+timedelta(minutes=20): continue
    mk=STAT.get(r['stat'])
    p=pl[lg].get(key(r['player']))
    if not mk or not p or mk not in p['markets'] or not p['markets'][mk].get('pmf'): continue
    pmf=p['markets'][mk]['pmf']; line=float(r['line'])
    raw=max(0.,min(1.,1-sum(pmf[:math.floor(line)+1])))
    po=calibrate(raw,cal['over|'+lg]); pu=calibrate(1-raw,cal['under|'+lg])
    kp=K.get((lg,key(r['player']),mk,line))
    status=inj.get((lg,key(r['player'])),'') or (p.get('injury_status') or '')
    bad=str(status).lower() not in ('','active','probable','not listed')
    mins=lg=='nba' and (p.get('cold_start') or (p.get('projected_minutes_adjusted') or 0)<25)
    for side,mp,ok,dec,mkt in (('More',po,r['over'],r['over_price'],kp),('Less',pu,r['under'],r['under_price'],None if kp is None else 1-kp)):
        if not ok: continue
        C.append(dict(league=lg,game=r['game'],start_utc=r['start_utc'],start_pt=st.astimezone(PT).strftime('%-I:%M %p PT'),player=r['player'],team=p.get('team'),
            stat=r['stat'],line=line,side=side,model_p=round(mp,4),market_p=None if mkt is None else round(mkt,4),gap=None if mkt is None else round(mp-mkt,4),
            board_decimal=dec,injury=status,minutes_flag=bool(mins),injury_flag=bad,market_id=r['market_id'],
            selection_id=r['over_selection_id' if side=='More' else 'under_selection_id']))
def ok(c,floor): return c['market_p'] is not None and not c['injury_flag'] and not c['minutes_flag'] and c['model_p']>=floor and 0<=c['gap']<0.10 and c['stat']!='points_rebounds_assists'
pick=[];g=collections.Counter();pp=set();tsd=set()
for floor in (0.75,0.70,0.65,0.60):
    for c in sorted([c for c in C if ok(c,floor)],key=lambda c:(-c['model_p'])):
        if len(pick)>=16: break
        if c['player'] in pp or g[c['game']]>=2 or (c['team'],c['side']) in tsd and g[c['game']]>=1 and any(x['team']==c['team'] and x['side']==c['side'] and x['game']==c['game'] for x in pick): continue
        c['tier']=f'model>={int(floor*100)}%'; pick.append(c); pp.add(c['player']); g[c['game']]+=1; tsd.add((c['team'],c['side']))
pick.sort(key=lambda c:(c['start_utc'],c['game'],-c['model_p']))
print('cands',len(C),'with kalshi ref',sum(c['market_p'] is not None for c in C),'picked',len(pick),collections.Counter(c['tier'] for c in pick))
json.dump(dict(built_at=datetime.now(PT).isoformat(),board_fetched_at=b['fetched_at'],picks=pick,cands=C),open(R+'/research/dabble16_daily/model_pick_2026-11-11_1100.json','w'),indent=1)
for c in pick: print(c['start_pt'],c['game'][:28],c['player'],c['side'],c['line'],c['stat'],c['model_p'],c['market_p'],c['board_decimal'],c['tier'])
