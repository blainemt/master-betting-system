# Leg selection for Oct 29 Kalshi bets. Calibrated % = avg(Model %, Kalshi mid) (cal_blend is fit on ~50% book lines, not ladder rungs).
import json,math,sys
R=json.load(open('/tmp/b29_scored2.json'))
BAD_INJ=('questionable','doubtful','out','day-to-day','not designated','ir')
def clean(r):
    if r['kind']=='prop':
        if r.get('injury_blocked') or (r.get('injury_status') and r['injury_status'].lower() in BAD_INJ): return False
        if any(f.startswith('injury') for f in r['flags']): return False
        if r['league']=='nba' and r['emin']<28: return False
    return r['ask']>0 and r['bid']>0 and r['ask']-r['bid']<=0.06
def pick(pool,key):
    best={}
    for r in pool:
        ev=r['event']+'|'+(r.get('player') or '')
        if ev not in best or key(r)<key(best[ev]): best[ev]=r
    return list(best.values())
mode=sys.argv[1]
if mode=='big':   # standard-ish legs, cal >= .80, not the soft rungs
    pool=[r for r in R if clean(r) and r['cal']>=.80 and r['ask']<=.92 and r['model']>=r['ask']-.03]
    legs=pick(pool,key=lambda r:r['ask'])   # lowest-ask rung that still clears cal>=.80 per event
else:             # soft alt floors: Model >= .90, cal >= .88
    pool=[r for r in R if clean(r) and r['model']>=.90 and r['cal']>=.88 and r['ask']<=.97]
    legs=pick(pool,key=lambda r:r['ask'])
legs.sort(key=lambda r:-r['cal'])
p=1;j=1
for i,r in enumerate(legs,1):
    p*=r['ask'];j*=r['cal']
    print(i,r['league'],r['game'],(r.get('player') or '')[:18],r['desc'][:34],'ask',r['ask'],'M',round(r['model'],3),'C',round(r['cal'],3),'prod',f'{p:.2e}','joint',f'{j:.2e}')
json.dump(legs,open(f'/tmp/b29_{mode}.json','w'))
