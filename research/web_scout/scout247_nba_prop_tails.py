# scout247: near-tip (<=6h) Kalshi NBA player-prop legs priced >=0.80, hit minus mid by tail type (YES on a low rung = 'bottom tail priced too fat'; NO on a high rung = 'top tail'); read-only, exploratory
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
    tk=r.get('ticker')
    if not r.get('player') or r.get('sport')!='nba': continue
    a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>6: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,(a+b)/2,a,r.get('market'),r.get('side'),1 if res[tk][0]==r.get('side') else 0,r.get('game_id') or r.get('event'),res[tk][1],r.get('cal_p'))
rows=[v for v in last.values() if 0.80<=v[1]<0.99]
P('NBA near-tip prop legs, mid 0.80-0.99:',len(rows),'settle dates',min(v[7] for v in rows),'to',max(v[7] for v in rows))
def rep(w,label):
    if len(w)<30: P(f'  {label:34s} n={len(w)} (too few)'); return
    y=np.array([x[5] for x in w]); m=np.array([x[1] for x in w]); a=np.array([x[2] for x in w])
    cp=np.array([x[8] if x[8] is not None else np.nan for x in w])
    d=y-m; g=collections.defaultdict(float)
    for x,di in zip(w,d): g[x[6]]+=di
    se=np.sqrt(sum(v*v for v in g.values()))/len(w)
    P(f'  {label:34s} n={len(w):4d} games {len(g):3d} hit {100*y.mean():5.1f}% mid {100*m.mean():5.1f} hit-mid {100*d.mean():+.1f} pp (cl se {100*se:.1f}) hit-ask {100*(y-a).mean():+.1f} mean cal_p {100*np.nanmean(cp):5.1f}')
for mk in ['player_threes','player_points','player_rebounds','player_assists']:
    P('==',mk)
    for sd,lab in [('yes','YES (bottom tail fat?)'),('no','NO (top tail fat?)')]:
        w=[x for x in rows if x[3]==mk and x[4]==sd]
        rep(w,lab)
        early=[x for x in w if x[7]<='2026-12-05']; late=[x for x in w if x[7]>'2026-12-05']
        rep(early,'  settled <=Dec 5'); rep(late,'  settled >Dec 5')
open('research/web_scout/scout247_nba_prop_tails.out.txt','w').write('\n'.join(out)+'\n')
