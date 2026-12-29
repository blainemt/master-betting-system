import json, random, math
from collections import defaultdict

legs=[]
with open('/workspace/master-betting/research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl') as f:
    for line in f:
        r=json.loads(line)
        if r['date']>='2026-12-27': continue
        legs.append(r)
print('legs',len(legs))

def w(r): return round(r['ask']-r['bid'],4)
def band(rs,maxw): return [r for r in rs if w(r)<=maxw+1e-9]

def split(d):
    if d<='2026-09-30': return 'train'
    if d<='2026-11-30': return 'test'
    if d<='2026-12-26': return 'holdout'
    return None

# single-leg checks
for name,flt in [('all',lambda r:True),('w1',lambda r:w(r)<=0.01+1e-9),('w2',lambda r:w(r)<=0.02+1e-9)]:
    for sp in ['test','holdout']:
        rs=[r for r in legs if flt(r) and split(r['date'])==sp]
        n=len(rs); hit=sum(r['outcome_hit'] for r in rs)/n
        # mid ROI
        cost=sum((r['bid']+r['ask'])/2 for r in rs)/n
        roi=sum(r['outcome_hit'] for r in rs)/n/cost-1
        # ask_taker ROI
        ac=sum(r['ask']+0.07*r['ask']*(1-r['ask']) for r in rs)/n
        aroi=sum(r['outcome_hit'] for r in rs)/n/ac-1
        print(f'{name} {sp} n={n} hit={hit:.4f} mid_roi={roi*100:.2f}% ask_roi={aroi*100:.2f}%')

# independent ticket sample: w2, k=8, test, mid & ask_taker, seed 777, 300 tickets/date max
for name,flt in [('w1',lambda r:w(r)<=0.01+1e-9),('w2',lambda r:w(r)<=0.02+1e-9)]:
    for k in [3,8]:
        for sp in ['test','holdout']:
            bydate=defaultdict(list)
            for r in legs:
                if flt(r) and split(r['date'])==sp: bydate[r['date']].append(r)
            rnd=random.Random(777+k+ord(name[1]))
            rois_mid=[]; rois_ask=[]
            for d,rs in sorted(bydate.items()):
                games=defaultdict(list)
                for r in rs: games[r['game']].append(r)
                gl=list(games)
                if len(gl)<k: continue
                for _ in range(300):
                    pick=rnd.sample(gl,k)
                    legs_p=[rnd.choice(games[g]) for g in pick]
                    y=all(l['outcome_hit'] for l in legs_p)
                    pm=math.prod((l['bid']+l['ask'])/2 for l in legs_p)
                    pa=math.prod(l['ask'] for l in legs_p)
                    fee=0.07*pa*(1-pa)
                    rois_mid.append((1 if y else 0)/pm-1)
                    rois_ask.append((1 if y else 0)/(pa+fee)-1)
            if rois_mid:
                print(f'{name} k={k} {sp} n={len(rois_mid)} mid_roi={sum(rois_mid)/len(rois_mid)*100:.2f}% ask_roi={sum(rois_ask)/len(rois_ask)*100:.2f}%')
