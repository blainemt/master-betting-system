# C5: pick one leg per (event,player) — the one with the best -ln(ask) among those passing; strict gates.
import json,math,collections
R=json.load(open('/tmp/c5_cands.json'))
R=[r for r in R if not r.get('illiq')]  # v2: MMs quoted the illiquid NHL prop legs near-locked (~11x for 41 legs) -> they cost hit-chance without paying; liquid legs only
R=[r for r in R if r['model_live']>=r['ask']-0.03]  # v2: no legs our live model says are overpriced (pay ~3% payout, cost ~8% hit chance)
R=[r for r in R if r['mid']>=0.78 and r['model_live']>=0.80 and r['cal']>=0.80 and 'proj+0.0' not in r['info']]
best={}
for r in R:
    k=(r['event'],'') if not r['player'] else ('P',r['player'])   # one leg per non-player event; one leg per player across all stats
    if k not in best or r['ask']<best[k]['ask']: best[k]=r
L=list(best.values())
# NHL player NO legs: <=8 per game, <=4 per team, best value first
keep=[];pg={};pt={}
for r in sorted(L,key=lambda r:r['ask']):
    if r['league']=='nhl' and r['player']:
        tm=r['ticker'].split('-')[2][:3].rstrip('0123456789')
        tm=r['ticker'].split('-')[2]; tm=tm[:2] if tm[:2] in('LA','SJ') else tm[:3]
        if pg.get(r['game'],0)>=8 or pt.get(tm,0)>=4: continue
        pg[r['game']]=pg.get(r['game'],0)+1; pt[tm]=pt.get(tm,0)+1
    keep.append(r)
L=keep
# NHL: one game-result leg per game (game OR spread), no Over totals in games with no-goal legs
g_nog={r['game'] for r in L if r['series']=='KXNHLGOAL'}
L=[r for r in L if not (r['series']=='KXNHLTOTAL' and r['side']=='yes' and r['game'] in g_nog)]
res={}
for r in sorted(L,key=lambda r:r['ask']):
    if r['series'] in('KXNHLGAME','KXNHLSPREAD'):
        if r['game'] in res: continue
        res[r['game']]=r
L=[r for r in L if r['series'] not in('KXNHLGAME','KXNHLSPREAD')]+list(res.values())
pa=math.prod(r['ask'] for r in L); jp=math.prod(r['cal'] for r in L)
print(len(L),'prod_ask',round(pa,5),'raw mult',round(1/pa,1),'joint P',round(jp,4))
for r in sorted(L,key=lambda r:r['game']): print(r['game'],r['desc'],r['ask'],round(r['cal'],3))
json.dump(L,open('/tmp/c5_legs.json','w'),indent=1)
