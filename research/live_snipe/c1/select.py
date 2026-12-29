# C1 (Oct 29 12:30 PM PT): one $1.50 Kalshi alt combo. EVERY leg Calibrated >= 75% (Blaine correction 12:31 PM).
# Calibrated = avg(Model %, Kalshi mid) as in b29. Fresh asks (c1 fetch), fresh injury gate. Lowest-ask rung per player-stat that clears 75%.
import sys,json,math; sys.path.insert(0,'/workspace/master-betting')
from datetime import datetime,timezone
from engine import injury_gate
R=json.load(open('/tmp/c1_scored.json'))
now=datetime.now(timezone.utc)
BAD=('questionable','doubtful','out','day-to-day','gtd','game-time','ir','suspended','not designated')
gate=injury_gate.load(now)
props=[r for r in R if r['kind']=='prop']
kept=gate.filter([dict(r,_i=i) for i,r in enumerate(props)])
keep={r['ticker'] for r in kept}
CAL_MIN=float(sys.argv[1]) if len(sys.argv)>1 else .75
def clean(r):
    if r['kind']=='prop':
        if r['ticker'] not in keep or r.get('injury_blocked'): return False
        if (r.get('injury_status') or '').lower() in BAD: return False
        if any(str(f).startswith('injury') for f in r.get('flags') or []): return False
        if r['league']=='nba' and (r.get('emin') or 0)<28: return False
        if datetime.fromisoformat(r['start_utc'])<=now: return False
    return r['ask']>0 and r['bid']>0 and r['ask']-r['bid']<=0.06 and r['ask']<=0.97
for r in R: r['cal']=(r['model']+r['mid'])/2
pool=[r for r in R if clean(r) and r['cal']>=CAL_MIN and r['model']>=r['ask']-0.05]
best={}
for r in pool:
    k=r['event']+'|'+(r.get('player') or '') if r['kind']=='prop' else 'GAMELINE|'+r['game']
    if k not in best or r['ask']<best[k]['ask']: best[k]=r
L=sorted(best.values(),key=lambda r:-r['cal'])
p=math.prod(r['ask'] for r in L); j=math.prod(r['cal'] for r in L)
print('legs',len(L),'prod_ask',f'{p:.3e}','raw mult',round(1/p,1),'exp mult after 2.46 haircut',round(1/(p*2.46),1),'joint cal',f'{j:.2e}')
from collections import Counter; print(Counter(r['game'] for r in L)); print(Counter(r['series'] for r in L))
for r in L: print(r['league'],r['game'],(r.get('player') or '')[:20],r['desc'][:34],'ask',r['ask'],'M',round(r['model'],3),'C',round(r['cal'],3))
json.dump(L,open('/tmp/c1_legs.json','w'),default=str)
