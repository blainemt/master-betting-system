# scout350: out-of-sample replication of scout #236 (Kalshi leg drift overreacts). Same leg construction as scout236; split by tip date (PT).
# Holdout = legs tipping on/after 2026-12-10 PT (after #236 was logged on Dec 9). Read-only, exploratory.
import json, numpy as np
from datetime import datetime, timezone, timedelta
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
PT=timezone(timedelta(hours=-8))
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
E={};L={}
for l in open('research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker'); a,b=r.get('ask'),r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0: continue
    k=(tk,r.get('side'))
    td=datetime.fromtimestamp(T(r['tip']),PT).strftime('%Y-%m-%d')
    rec=(lead,a,b,r.get('sport'),r.get('market'),1 if res[tk]==r.get('side') else 0,td,r.get('fee'),r.get('game_id') or r.get('event'),r.get('cal_p'))
    if lead>=8 and (k not in E or lead>E[k][0]): E[k]=rec
    if lead<=3 and (k not in L or lead<L[k][0]): L[k]=rec
rows=[]
for k in E:
    if k in L and E[k][2]>0 and L[k][2]>0 and (E[k][1]-E[k][2])<=0.06 and (L[k][1]-L[k][2])<=0.06:
        e,l=E[k],L[k]; rows.append(dict(d=(l[1]+l[2])/2-(e[1]+e[2])/2,ask=l[1],mid=(l[1]+l[2])/2,y=l[5],sport=l[3],mkt=l[4],td=l[6],fee=l[7] if l[7] is not None else 0.07*l[1]*(1-l[1]),g=l[8],cal=l[9]))
P('legs:',len(rows),'tip dates',min(r['td'] for r in rows),'to',max(r['td'] for r in rows))
def rep(v,label):
    if len(v)<15: P(f'  {label:30s} n={len(v)} (too few)'); return
    y=np.array([x['y'] for x in v]); m=np.array([x['mid'] for x in v]); a=np.array([x['ask'] for x in v]); fee=np.array([x['fee'] for x in v])
    # game-clustered se of hit-mid
    gs={}
    for x in v: gs.setdefault(x['g'],[]).append(x['y']-x['mid'])
    resid=y-m; G=len(gs); s=np.array([sum(z) for z in gs.values()]); se=np.sqrt(((s-s.mean()*0)**2).sum())/len(v) if G>1 else float('nan')
    P(f'  {label:30s} n={len(v):5d} games {G:4d} drift {np.mean([x["d"] for x in v])*100:+5.1f}c hit {y.mean()*100:5.1f}% mid {m.mean()*100:5.1f}% hit-mid {100*resid.mean():+.1f} pp (cl se {100*se:.1f}) ask-pnl {100*(y-a-fee).mean():+.2f}c')
for name,sub in [('TRAIN tip < 2026-12-10',[r for r in rows if r['td']<'2026-12-10']),('HOLDOUT tip >= 2026-12-10',[r for r in rows if r['td']>='2026-12-10'])]:
    P('=====',name)
    for lo in [0.0,0.70,0.80]:
        P(f'== late ask >= {lo:.2f}')
        for lab,f in [('faded (drift<=-4c)',lambda x:x['d']<=-0.04),('flat',lambda x:-0.04<x['d']<0.04),('steamed (drift>=+4c)',lambda x:x['d']>=0.04)]:
            rep([x for x in sub if f(x) and lo<=x['ask']<0.99],lab)
P('===== HOLDOUT by sport, late ask>=0.70')
H=[r for r in rows if r['td']>='2026-12-10' and 0.70<=r['ask']<0.99]
for sp in sorted(set(r['sport'] for r in H)):
    for lab,f in [('faded',lambda x:x['d']<=-0.04),('steamed',lambda x:x['d']>=0.04)]:
        rep([x for x in H if x['sport']==sp and f(x)],f'{sp} {lab}')
P('===== HOLDOUT late ask>=0.80 & cal_p>=0.80 steamed (rule-relevant)')
rep([x for x in rows if x['td']>='2026-12-10' and x['ask']>=0.80 and x['ask']<0.99 and (x['cal'] or 0)>=0.80 and x['d']>=0.04],'steamed into 80s, cal>=0.80')
rep([x for x in rows if x['td']<'2026-12-10' and x['ask']>=0.80 and x['ask']<0.99 and (x['cal'] or 0)>=0.80 and x['d']>=0.04],'TRAIN same')

P('===== TRAIN faded, late ask>=0.70: by sport/market and game concentration')
F=[x for x in rows if x['td']<'2026-12-10' and x['d']<=-0.04 and 0.70<=x['ask']<0.99]
for sm in sorted(set((x['sport'],x['mkt']) for x in F),key=str):
    v=[x for x in F if (x['sport'],x['mkt'])==sm]; P(f'  {sm[0]}/{sm[1]} n={len(v)} games={len(set(x["g"] for x in v))} hit-mid {100*np.mean([x["y"]-x["mid"] for x in v]):+.1f} pp')
from collections import Counter
c=Counter(x['g'] for x in F); top=c.most_common(3)
P('  top games (legs):',top,' share of legs in top 3 games:',round(sum(n for _,n in top)/len(F),2))
drop=[x for x in F if x['g'] not in dict(top)]
rep(drop,'faded excl top-3 games')
P('  faded legs by tip date:',sorted(Counter(x['td'] for x in F).items()))
open('research/web_scout/scout350_drift_oos.out.txt','w').write('\n'.join(out)+'\n')
