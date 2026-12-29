"""Finalize Nov 12 Dabble16: pick.json (Voronkov excluded: 5-8 min TOI / 11 of 16 GP scratch risk) with Geekie (2nd MTL@BOS leg, Less/Less same game)
-> Chig Okonkwo Less 4.5 receptions (WSH@NYG, market-only: Kalshi+Dabble no-vig, no promoted NFL model). Re-fetch live board and check exact strike/side."""
import json, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True; sys.path.insert(0,'/workspace/master-betting')
from feeds import dabble_board as d
L='/workspace/master-betting/research/live_snipe/nov12_dabble16'
P=[c for c in json.load(open(L+'/pick.json')) if c['player']!='Morgan Geekie']
C=json.load(open(L+'/cands.json'))['cands']
ok=[c for c in C if c['player']=='Chig Okonkwo' and c['stat']=='receptions' and c['side']=='Less' and c['line']==4.5][0]
ok=dict(ok,team='WSH',mkt_p=round((ok['kalshi_mid_p']+ok['dabble_novig_p'])/2,4),score=None,market_only=True,injury='Active (ESPN: full participant Tue walkthrough)')
P.append(ok)
b=d.fetch(('nba','nhl','nfl')); d.save(b); ix=d.index(b)
for c in P:
    st,detail=d.check(dict(league=c['league'],player=c['player'],stat=c['stat'],line=c['line'],selection='over' if c['side']=='More' else 'under',dabble_fixture_id=c['fixture_id']),b,ix)
    c['live_check']=[st,detail]; c['live_checked_at']=b['fetched_at']
P.sort(key=lambda c:(c['start_utc'],c['game'],-(c['mkt_p'])))
json.dump(dict(board_fetched_at=b['fetched_at'],built_at=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),picks=P),open(L+'/final.json','w'),indent=1)
j=1
for c in P: j*=c['mkt_p']; print(c['start_pt'],c['game'][:30],'|',c['player'],c['team'],c['side'],c['line'],c['stat'],c['model_p'],c['mkt_p'],c['live_check'])
print(len(P),'mkt indep joint',j, b['fetched_at'])
