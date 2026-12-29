# scout237: do >=80% Kalshi legs fail together? within-game and within-day residual correlation on settled forward-tracker legs; read-only, exploratory
import json, numpy as np, collections, itertools, random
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
L={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>6: continue
    k=(tk,r.get('side'))
    if k not in L or lead<L[k][0]: L[k]=(lead,(a+b)/2,1 if res[tk][0]==r.get('side') else 0,r.get('sport'),r.get('market'),str(r.get('game_id') or r.get('event')),r['tip'][:10],tk)
legs=[v for v in L.values() if 0.80<=v[1]<0.99]
# keep one side per ticker (avoid yes/no of same ticker) and one rung per player-market? keep all rungs but flag same-event-prefix pairs
P('legs mid 0.80-0.99 within 6h:',len(legs))
def pairs(group_key,label,same_ok):
    g=collections.defaultdict(list)
    for v in legs: g[group_key(v)].append(v)
    num=0; den1=0; n=0; jp=[];jq=[]
    for k,vs in g.items():
        for x,y in itertools.combinations(vs,2):
            if not same_ok(x,y): continue
            rx=x[2]-x[1]; ry=y[2]-y[1]; num+=rx*ry; n+=1
            jp.append(x[2]*y[2]); jq.append(x[1]*y[1])
    if n<50: P(f'  {label}: n pairs {n} (too few)'); return
    vx=np.mean([v[1]*(1-v[1]) for v in legs])
    P(f'  {label}: pairs {n} groups {len(g)} mean resid product {num/n:+.5f} -> approx corr {num/n/vx:+.3f}; joint hit {np.mean(jp)*100:.1f}% vs product of mids {np.mean(jq)*100:.1f}% ({(np.mean(jp)-np.mean(jq))*100:+.1f} pp)')
pre=lambda v: v[7].rsplit('-',1)[0]
diffplayer=lambda x,y: pre(x)!=pre(y)
P('== same game (different ticker prefix, i.e. different player/market line)')
pairs(lambda v:v[5],'all sports',diffplayer)
for sp in sorted(set(v[3] for v in legs),key=str):
    pairs(lambda v,sp=sp:(v[5] if v[3]==sp else None),f'{sp}',lambda x,y,sp=sp: diffplayer(x,y) and x[3]==sp)
P('== same day, different games (slate-level)')
random.seed(1)
sub=legs if len(legs)<4000 else random.sample(legs,4000)
g=collections.defaultdict(list)
for v in sub: g[v[6]].append(v)
num=0;n=0;jp=[];jq=[]
for d,vs in g.items():
    for x,y in itertools.combinations(vs,2):
        if x[5]==y[5]: continue
        num+=(x[2]-x[1])*(y[2]-y[1]); n+=1; jp.append(x[2]*y[2]); jq.append(x[1]*y[1])
vx=np.mean([v[1]*(1-v[1]) for v in legs])
P(f'  cross-game same-day: pairs {n} approx corr {num/n/vx:+.4f}; joint {np.mean(jp)*100:.2f}% vs product {np.mean(jq)*100:.2f}%')
P('== daily hit minus mean mid (slate shocks)')
for d,vs in sorted(collections.defaultdict(list,{k:v for k,v in itertools.groupby(sorted(legs,key=lambda v:v[6]),key=lambda v:v[6])}).items()):
    vs=list(vs)
for d in sorted(set(v[6] for v in legs)):
    vs=[v for v in legs if v[6]==d]
    if len(vs)<50: continue
    y=np.mean([v[2] for v in vs]); m=np.mean([v[1] for v in vs])
    P(f'  {d} n={len(vs)} hit {y*100:.1f}% mid {m*100:.1f}% diff {100*(y-m):+.1f} pp (binomial se {100*np.sqrt(m*(1-m)/len(vs)):.1f})')
open('research/web_scout/scout237_leg_cofailure.out.txt','w').write('\n'.join(out)+'\n')
