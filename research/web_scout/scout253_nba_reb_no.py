# scout253: NBA rebounds NO legs (player stays under X rebounds): forward tracker near-tip and earlier, plus our real tickets; read-only, exploratory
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
near={}; early={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('sport')!='nba' or not r.get('player'): continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0: continue
    k=(tk,r.get('side'))
    v=(lead,(a+b)/2,a,r.get('market'),r.get('side'),1 if res[tk][0]==r.get('side') else 0,r.get('game_id'),res[tk][1],r.get('threshold'),r.get('proj_min'),r.get('cal_p'))
    if lead<=6 and (k not in near or lead<near[k][0]): near[k]=v
    if 12<=lead<=36 and (k not in early or lead>early[k][0]): early[k]=v
def rep(s,label,ai=2):
    if len(s)<25: P(f'  {label:36s} n={len(s)} (too few)'); return
    y=np.array([v[5] for v in s]); m=np.array([v[1] for v in s]); a=np.array([v[2] for v in s]); d=y-m
    g=collections.defaultdict(float)
    for v,di in zip(s,d): g[v[6]]+=di
    se=np.sqrt(sum(x*x for x in g.values()))/len(s)
    P(f'  {label:36s} n={len(s):4d} games {len(g):3d} hit {100*y.mean():5.1f} mid {100*m.mean():5.1f} hit-mid {100*d.mean():+.1f} (cl se {100*se:.1f}) hit-ask {100*(y-a).mean():+.1f} cal_p {100*np.nanmean([v[10] if v[10] is not None else np.nan for v in s]):.1f}')
for nm,D in [('near tip <=6h',near),('12-36h out',early)]:
    P('== tracker',nm)
    for mk in ['player_rebounds','player_points','player_assists']:
        for sd in ['no','yes']:
            s=[v for v in D.values() if v[3]==mk and v[4]==sd and 0.80<=v[1]<0.99]
            rep(s,f'{mk} {sd} mid .80-.99')
    s=[v for v in D.values() if v[3]=='player_rebounds' and v[4]=='no' and 0.80<=v[1]<0.99]
    for th in sorted(set(v[8] for v in s)): rep([v for v in s if v[8]==th],f'   reb NO X={th}')
    rep([v for v in s if v[7]<='2026-12-05'],'   reb NO settled <=Dec 5'); rep([v for v in s if v[7]>'2026-12-05'],'   reb NO settled >Dec 5')
legs={}
for l in open('data/real_kalshi_combos.jsonl'):
    try: r=json.loads(l)
    except: continue
    if not isinstance(r,dict) or r.get('event') is not None or not isinstance(r.get('legs'),list): continue
    for g in r['legs']:
        if isinstance(g,dict) and g.get('outcome') in ('hit','miss') and g.get('side_ask') is not None:
            legs.setdefault((g.get('market_ticker'),g.get('side')),g)
rb=[g for g in legs.values() if str(g.get('market_ticker','')).startswith('KXNBAREB-') and g.get('side')=='no']
P('== real tickets KXNBAREB NO (unique legs)')
for lo,hi in [(0.7,0.85),(0.85,0.92),(0.92,1.01)]:
    s=[g for g in rb if lo<=float(g['side_ask'])<hi]
    if len(s)<15: P(f'  ask [{lo},{hi}) n={len(s)}'); continue
    y=np.mean([g['outcome']=='hit' for g in s]); a=np.mean([float(g['side_ask']) for g in s])
    P(f'  ask [{lo},{hi}) n={len(s)} hit {100*y:.1f} ask {100*a:.1f} hit-ask {100*(y-a):+.1f} games {len(set(g["market_ticker"].split("-")[1] for g in s))} dates {sorted(set(g["market_ticker"].split("-")[1][:7] for g in s))}')
open('research/web_scout/scout253_nba_reb_no.out.txt','w').write('\n'.join(out)+'\n')
