#!/usr/bin/env python3
"""MR-48 addendum: Exp-251-style normal ladder fit (same logic as run_mr47_F.fit) on the dec09 cbbpool 14:13 PT snapshot; P_NO per spread-NO leg."""
import json,sys,collections,numpy as np
from scipy.special import ndtr
from scipy.optimize import least_squares
ROOT='/workspace/master-betting'; HP=ROOT+'/research/live_snipe/dec09_hp/'; MY=ROOT+'/research/model_continuous/mr48_dec09_scoring_2026-12-09/'
sys.dont_write_bytecode=True
def fit(points):
    pts=[(t,x,p) for t,x,p in points if 0.02<=p<=0.98]
    teams=sorted({t for t,_,_ in pts})
    if len(pts)<3 or len({x for _,x,_ in pts})<2 or not (1<=len(teams)<=2): return None
    A=teams[0]; sgn=np.array([1.0 if t==A else -1.0 for t,_,_ in pts]); xs=np.array([x for _,x,_ in pts]); ps=np.array([p for _,_,p in pts])
    def r(th): return ndtr((sgn*th[0]-xs)/th[1])-ps
    best=None
    for s0 in (-30,-15,0,15,30):
        try: o=least_squares(r,[s0,11.0],bounds=([-80,3],[80,40]))
        except Exception: continue
        if o.success and (best is None or o.cost<best.cost): best=o
    if best is None: return None
    S,sd=best.x; return dict(A=A,SA=float(S),sd=float(sd),teams=teams,n=len(pts))
team_of=lambda s:s.split(' wins by over')[0].strip()
C=json.load(open(HP+'cbbpool.json')); gs=collections.defaultdict(list)
for c in C:
    if c.get('mkt')=='SPREAD': gs[str(c['game'])].append(c)
F={}
for g,cs in gs.items():
    pts=[(team_of(c['yes_sub']),float(c['X']),(c['yes_bid']+c['yes_ask'])/2) for c in cs if c['bet_side']=='yes' and c.get('yes_bid') is not None and c.get('yes_ask') is not None and 0<c['yes_bid']<c['yes_ask']<1 and c.get('X') is not None]
    F[g]=fit(pts)
out={}
for c in C:
    if c.get('mkt')!='SPREAD' or c['bet_side']!='no': continue
    f=F.get(str(c['game']))
    if not f: continue
    team=team_of(c['yes_sub']); S=f['SA'] if team==f['A'] else -f['SA']
    out[c['t']]=dict(S_fit=S,sd_fit=f['sd'],npts=f['n'],p_ladder_no=1-float(ndtr((S-c['X'])/f['sd'])),ask=c['ask'],mid=(c['no_ask']+c['no_bid'])/2,X=c['X'])
json.dump(out,open(MY+'ladder_fits_dec09.json','w'),indent=0)
P=json.load(open(HP+'placed_DEC09A.json'))
print('S1 legs: ticker ask mid ladder recorded_p S_fit sd_fit npts')
for l in P['legs']:
    o=out[l['ticker']]; print(l['ticker'].split('-',1)[1],l['side_ask'],round(o['mid'],3),round(o['p_ladder_no'],4),round(l['model_p'],4),round(o['S_fit'],2),round(o['sd_fit'],2),o['npts'])
print('prod ladder',np.prod([out[l['ticker']]['p_ladder_no'] for l in P['legs']]),'prod ask',np.prod([l['side_ask'] for l in P['legs']]),'prod mid',np.prod([out[l['ticker']]['mid'] for l in P['legs']]))
