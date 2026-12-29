# Forward-tracker slices for the Dec 10 calibration pass (read-only).
import json,collections,datetime as dt,random
res={}
for l in open('research/forward_tracker/results.jsonl'):
    r=json.loads(l); res[r['ticker']]=r
last={}
for l in open('research/forward_tracker/log.jsonl'):
    r=json.loads(l)
    if r.get('src')!='live': continue
    try:
        if dt.datetime.fromisoformat(r['logged_at'])>=dt.datetime.fromisoformat(r['tip']): continue
    except Exception: continue
    k=r['leg']
    if k not in last or r['logged_at']>last[k]['logged_at']: last[k]=r
rows=[]
for k,r in last.items():
    x=res.get(r['ticker'])
    if not x or x.get('status')!='finalized' or x.get('result') not in ('yes','no'): continue
    r['hit']=int(x['result']==r['side']); r['d']=r['tip'][:10]; rows.append(r)
def ci(v):
    g=collections.defaultdict(list)
    for r in v: g[r['game_id']].append(r['hit']-r['ask'])
    G=list(g.values()); bs=[]
    random.seed(1)
    for _ in range(400):
        s=[random.choice(G) for _ in G]; f=[a for z in s for a in z]; bs.append(sum(f)/len(f))
    bs.sort(); return bs[10],bs[389]
def rep(name,v):
    if not v: print(name,'n 0'); return
    n=len(v); h=sum(r['hit'] for r in v)/n; a=sum(r['ask'] for r in v)/n; m=sum(r['model_p'] for r in v)/n
    c=sum(r['cal_p'] for r in v if r.get('cal_p') is not None)/max(1,sum(1 for r in v if r.get('cal_p') is not None))
    g=len(set(r['game_id'] for r in v)); lo,hi=ci(v) if g>=5 else (float('nan'),)*2
    print(f"{name}: n {n} games {g} hit {h:.3f} ask {a:.3f} model {m:.3f} cal {c:.3f} hit-ask {h-a:+.3f} [{lo:+.3f},{hi:+.3f}]")
D9=[r for r in rows if r['d']=='2026-12-10']
print('graded legs',len(rows),'Dec 10 tip-date legs',len(D9))
for sp in ('ncaab','nhl','nba'):
    for mk in sorted(set(r['market'] for r in D9)):
        for sd in ('yes','no'):
            v=[r for r in D9 if r['sport']==sp and r['market']==mk and r['side']==sd]
            if v: rep(f'Dec10 {sp}|{mk}|{sd}',v)
print('-- ncaab spread NO by model_p - ask (all dates)')
S=[r for r in rows if r['sport']=='ncaab' and r['market']=='spread' and r['side']=='no']
for lo,hi in ((-1,0),(0,0.02),(0.02,0.04),(0.04,1)):
    rep(f'  gap [{lo},{hi})',[r for r in S if lo<=r['model_p']-r['ask']<hi])
print('-- ncaab spread NO by rung threshold (all dates)')
for lo,hi in ((0,10),(10,20),(20,30),(30,45),(45,200)):
    rep(f'  rung [{lo},{hi})',[r for r in S if r['threshold'] is not None and lo<=r['threshold']<hi])
print('-- ncaab spread NO by ask band')
for lo,hi in ((0.8,0.85),(0.85,0.9),(0.9,0.95),(0.95,1.01)):
    rep(f'  ask [{lo},{hi})',[r for r in S if lo<=r['ask']<hi])
print('-- ncaab total YES since Dec 9 (yesterday proposal test)')
for sd in ('yes','no'):
    rep(f'  total {sd} Dec9+',[r for r in rows if r['sport']=='ncaab' and r['market']=='total' and r['side']==sd and r['d']>='2026-12-10'])
print('-- ncaab spread NO, ask in [0.85,0.95), by model_p-ask (placed band)')
B=[r for r in S if 0.85<=r['ask']<0.95]
for lo,hi in ((-1,0),(0,0.02),(0.02,0.04),(0.04,1)):
    rep(f'  gap [{lo},{hi})',[r for r in B if lo<=r['model_p']-r['ask']<hi])
print('-- nba rebounds YES by threshold, all dates and Dec 10')
R=[r for r in rows if r['sport']=='nba' and 'reb' in r['market'] and r['side']=='yes']
for lo,hi in ((0,3),(3,6),(6,100)):
    rep(f'  reb yes thr [{lo},{hi}) all',[r for r in R if r.get('threshold') is not None and lo<=r['threshold']<hi])
    rep(f'  reb yes thr [{lo},{hi}) ask .85-.95',[r for r in R if r.get('threshold') is not None and lo<=r['threshold']<hi and 0.85<=r['ask']<0.95])
print('-- nba points NO ask .85-.95 by threshold')
P=[r for r in rows if r['sport']=='nba' and 'point' in r['market'] and r['side']=='no' and 0.85<=r['ask']<0.95]
for lo,hi in ((0,15),(15,25),(25,100)):
    rep(f'  pts no thr [{lo},{hi})',[r for r in P if r.get('threshold') is not None and lo<=r['threshold']<hi])
print('markets',sorted(set(r['market'] for r in rows if r['sport']=='nba'))[:30])
