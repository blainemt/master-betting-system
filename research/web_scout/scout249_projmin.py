# scout249: near-tip (<=6h) Kalshi NBA prop legs at mid 0.80-0.99, hit minus mid by our proj_min bucket and side; read-only, exploratory
import json, numpy as np, collections
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=(r['result'],r.get('settled','')[:10])
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('sport')!='nba' or not r.get('player') or r.get('proj_min') is None: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>6: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,(a+b)/2,r.get('side'),1 if res[tk][0]==r.get('side') else 0,r.get('game_id'),float(r['proj_min']),res[tk][1],r.get('market'),a,r.get('cal_p'))
w=[v for v in last.values() if 0.80<=v[1]<0.99]
P('legs',len(w),'proj_min p10/25/50/75/90',np.percentile([v[5] for v in w],[10,25,50,75,90]).round(1).tolist())
def rep(s,label):
    if len(s)<25: P(f'  {label:30s} n={len(s)} (too few)'); return
    d=np.array([v[3]-v[1] for v in s]); g=collections.defaultdict(float)
    for v,di in zip(s,d): g[v[4]]+=di
    se=np.sqrt(sum(x*x for x in g.values()))/len(s)
    c=np.nanmean([v[9] if v[9] is not None else np.nan for v in s])
    P(f'  {label:30s} n={len(s):4d} games {len(g):3d} hit-mid {100*d.mean():+.1f} (cl se {100*se:.1f}) hit-ask {100*np.mean([v[3]-v[8] for v in s]):+.1f} mid {100*np.mean([v[1] for v in s]):.1f} cal_p {100*c:.1f}')
for sd in ['yes','no']:
    P('== side',sd)
    for lo,hi in [(0,24),(24,30),(30,34),(34,60)]:
        s=[v for v in w if v[2]==sd and lo<=v[5]<hi]
        rep(s,f'proj_min [{lo},{hi})'); rep([v for v in s if v[6]<='2026-12-05'],'   settled <=Dec 5'); rep([v for v in s if v[6]>'2026-12-05'],'   settled >Dec 5')
    s=[v for v in w if v[2]==sd and v[5]>=34]
    for mk in sorted(set(v[7] for v in s)): rep([v for v in s if v[7]==mk],f'   34+ {mk}')
open('research/web_scout/scout249_projmin.out.txt','w').write('\n'.join(out)+'\n')
