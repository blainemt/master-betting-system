# scout248: near-tip Kalshi CBB spread YES legs (team wins by more than X) priced 0.80-0.99 vs NO legs; read-only, exploratory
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
last={}; mkc=collections.Counter(); mkres=collections.Counter()
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('sport')!='ncaab' or r.get('player'): continue
    tk=r.get('ticker'); mkc[r.get('market')]+=1
    if tk in res: mkres[r.get('market')]+=1
    a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>6: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k]['lead']: last[k]=dict(lead=lead,mid=(a+b)/2,ask=a,sp=a-b,mk=r.get('market'),side=r.get('side'),y=1 if res[tk][0]==r.get('side') else 0,g=r.get('game_id') or r.get('event'),d=res[tk][1],x=r.get('threshold'),cal=r.get('cal_p'))
P('ncaab log rows by market',dict(mkc),'settled-ticker rows',dict(mkres))
def rep(w,label):
    if len(w)<25: P(f'  {label:36s} n={len(w)} (too few)'); return
    y=np.array([x['y'] for x in w]); m=np.array([x['mid'] for x in w]); a=np.array([x['ask'] for x in w]); c=np.array([x['cal'] or np.nan for x in w]); d=y-m
    g=collections.defaultdict(float)
    for x,di in zip(w,d): g[x['g']]+=di
    se=np.sqrt(sum(v*v for v in g.values()))/len(w)
    P(f'  {label:36s} n={len(w):4d} games {len(g):3d} hit {100*y.mean():5.1f} mid {100*m.mean():5.1f} hit-mid {100*d.mean():+.1f} (cl se {100*se:.1f}) hit-ask {100*(y-a).mean():+.1f} cal_p {100*np.nanmean(c):5.1f} mean width {100*np.mean([x["sp"] for x in w]):.1f}c')
for lo,hi in [(0.70,0.80),(0.80,0.90),(0.90,0.99)]:
    P(f'== spread legs, mid {lo}-{hi}')
    for sd in ['yes','no']:
        w=[x for x in last.values() if x['mk']=='spread' and x['side']==sd and lo<=x['mid']<hi]
        rep(w,f'spread {sd}')
        rep([x for x in w if x['d']<='2026-12-05'],'   settled <=Dec 5'); rep([x for x in w if x['d']>'2026-12-05'],'   settled >Dec 5')
        if sd=='yes':
            rep([x for x in w if x['x'] is not None and x['x']<5],'   X < 5'); rep([x for x in w if x['x'] is not None and x['x']>=5],'   X >= 5')
            rep([x for x in w if x['sp']<0.03],'   width <3c'); rep([x for x in w if x['sp']>=0.03],'   width >=3c')
open('research/web_scout/scout248_cbb_spread_yes.out.txt','w').write('\n'.join(out)+'\n')
