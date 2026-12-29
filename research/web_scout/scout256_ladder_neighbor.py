# scout256: Kalshi near-tip ladder neighbor residual. For each ladder (game, market, player/team, side) using each rung's last quote within 3h of tip (rungs may differ by minutes),
# interpolate each interior rung's mid from its two neighbor rungs (linear in threshold, logit space); residual = mid - interp.
# Does a rung priced rich/cheap vs its neighbors miss/beat its own mid? read-only, exploratory
import json, numpy as np, collections
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
lg=lambda p: np.log(p/(1-p))
ex=lambda z: 1/(1+np.exp(-z))
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=(r['result'],r.get('settled',''))
lad=collections.defaultdict(dict)  # key -> slot -> {thr: row}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b,th=r.get('ask'),r.get('bid'),r.get('threshold')
    if tk not in res or a is None or b is None or a<=b or th is None or not r.get('tip') or not r.get('logged_at') : continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    key=(r.get('game_id'),r.get('market'),r.get('player') or r.get('team'),r.get('side'))
    cur=lad[key].get(float(th))
    if cur is not None and cur['lead']<=lead: continue
    lad[key][float(th)]=dict(lead=lead,m=(a+b)/2,a=a,b=b,y=1 if res[tk][0]==r.get('side') else 0,day=res[tk][1][:10],sport=r.get('sport'),mkt=r.get('market'),game=r.get('game_id'),side=r.get('side'))
rows=[]
for key,slots in lad.items():
    L=slots; th=sorted(L)
    if len(th)<3: continue
    for i in range(1,len(th)-1):
        x0,x,x1=th[i-1],th[i],th[i+1]; m0,m,m1=[min(max(L[t]['m'],0.01),0.99) for t in (x0,x,x1)]
        w=(x-x0)/(x1-x0); interp=ex((1-w)*lg(m0)+w*lg(m1))
        d=dict(L[x]); d['res']=m-interp; rows.append(d)
rows=[x for x in rows if 0.70<=x['m']<=0.97]
P('interior near-tip rungs, mid 0.70-0.97:',len(rows),'days',min(x['day'] for x in rows),'to',max(x['day'] for x in rows))
def show(lbl,sel):
    if len(sel)<30: P(f'  {lbl:30s} n={len(sel)} (too few)'); return
    y=np.array([x['y'] for x in sel],float); m=np.array([x['m'] for x in sel]); a=np.array([x['a'] for x in sel]); g=np.array([str(x['game']) for x in sel])
    r=y-m; se=np.sqrt(sum(r[g==v].sum()**2 for v in np.unique(g)))/len(r)
    P(f'  {lbl:30s} n={len(sel):5d} games={len(np.unique(g)):4d} hit {100*y.mean():5.1f} mid {100*m.mean():5.1f} hit-mid {100*r.mean():+5.1f} (cl se {100*se:.1f}) hit-ask {100*(y-a).mean():+5.1f}')
for half,cond in (('all',lambda x:True),('settle<=Dec6',lambda x:x['day']<='2026-12-06'),('settle>Dec6',lambda x:x['day']>'2026-12-06')):
    P(half); S=[x for x in rows if cond(x)]
    show('rich vs neighbors (res>=+2c)',[x for x in S if x['res']>=0.02])
    show('mild rich (+0.5..+2c)',[x for x in S if 0.005<=x['res']<0.02])
    show('in line (|res|<0.5c)',[x for x in S if abs(x['res'])<0.005])
    show('mild cheap (-2..-0.5c)',[x for x in S if -0.02<x['res']<=-0.005])
    show('cheap vs neighbors (res<=-2c)',[x for x in S if x['res']<=-0.02])
for sp in ('ncaab','nba','nhl'):
    S=[x for x in rows if x['sport']==sp]; P(sp)
    show('rich (>=+2c)',[x for x in S if x['res']>=0.02]); show('cheap (<=-2c)',[x for x in S if x['res']<=-0.02]); show('rest',[x for x in S if abs(x['res'])<0.02])
P('by market (rich>=2c / cheap<=-2c)')
for mk in sorted(set(x['mkt'] for x in rows)):
    S=[x for x in rows if x['mkt']==mk]
    if len(S)<100: continue
    show(mk+' rich',[x for x in S if x['res']>=0.02]); show(mk+' cheap',[x for x in S if x['res']<=-0.02])
open('research/web_scout/scout256_ladder_neighbor.out.txt','w').write('\n'.join(out)+'\n')
