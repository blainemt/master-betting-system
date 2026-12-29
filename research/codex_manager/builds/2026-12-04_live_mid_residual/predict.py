#!/usr/bin/env python3
"""Frozen paper forecast from an as-recorded quote and ESPN play list, JSON stdin/stdout."""
import hashlib,json,math,sys
from pathlib import Path
from bisect import bisect_right
ROOT=Path('/workspace/master-betting')
sys.path.insert(0,str(ROOT/'research/live_game'))
import clock_model as cm
COEF=[-0.09567107271102994,-0.2232920973748327,0.062459050711226566,0.0348691782980073,0.019734854980775325]
def lp(p):
 p=min(.999,max(.001,p));return math.log(p/(1-p))
def predict(obj):
 # Capture must provide already observed ESPN plays in source format; caller must
 # persist receipt timestamps before using this forecast, as prereg requires.
 if obj.get('sport')!='nba' or obj.get('market')!='ML':raise ValueError('NBA moneyline only')
 if obj.get('game_in_progress') is not True:raise ValueError('game must be live at quote receipt')
 t=cm.parse_iso(obj['quote_observed_at']);start=cm.parse_iso(obj['start_utc'])
 if t<start:raise ValueError('pre-start quote')
 ah=float(obj['home_ask']);aa=float(obj['away_ask'])
 if not (0<ah<1 and 0<aa<1 and ah+aa>=1):raise ValueError('invalid or crossed asks')
 raw=obj['plays']
 if any(not p.get('_received_at') for p in raw):raise ValueError('play receipt timestamps required')
 observed=[p for p in raw if cm.parse_iso(p['_received_at'])<=t]
 plays=list(cm.iter_plays({'plays':observed}));plays.sort(key=lambda p:cm.parse_iso(p['wallclock']))
 pts=[cm.parse_iso(p['wallclock']).timestamp() for p in plays];idx=bisect_right(pts,t.timestamp())-1
 if idx<0:raise ValueError('no as-of state')
 pl=plays[idx]
 if t.timestamp()-pts[idx]>120 or pl['in_ot']:raise ValueError('stale state or overtime')
 old=bisect_right(pts,t.timestamp()-300)-1
 if old<0:raise ValueError('no five-minute baseline')
 clock=cm.predict(json.loads((ROOT/'research/live_game/results/clock_emp_v1_train.json').read_text()),pl['sec_rem'],False,pl['margin'],pl['total'],'ML','home',None)
 mid=(ah+1-aa)/2
 x=[1,lp(clock)-lp(mid),pl['margin']/15,pl['sec_rem']/2880,(pl['margin']-plays[old]['margin'])/10]
 z=lp(mid)+sum(a*b for a,b in zip(COEF,x));p=min(.999,max(.001,1/(1+math.exp(-z))))
 edges=[p-ah,1-p-aa];side='home' if edges[0]>=edges[1] else 'away'
 return {'mid':mid,'model_home':p,'home_ask':ah,'away_ask':aa,'best_side':side,'best_edge':max(edges),'eligible_thresholds':[v for v in [.03,.05,.10] if max(edges)>v],'play_wallclock':pl['wallclock'],'state_age_sec':t.timestamp()-pts[idx]}
if __name__=='__main__':print(json.dumps(predict(json.load(sys.stdin)),sort_keys=True))
