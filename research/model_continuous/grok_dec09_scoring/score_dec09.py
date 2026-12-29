"""Score Dec 9 2026 forward-tracker legs (last pre-tip snapshot) vs Kalshi results. EXPOSED diagnostics, not held-out OOS.
Own cache only. Delta = model - ask (negative = model better). Game-clustered bootstrap B=2000 seed 20261203."""
import json, math, random, collections
import numpy as np
L=json.load(open('dec09_legs.json'))['legs']; R=json.load(open('dec09_results.json')); RES=R['results']
rows=[]; pend=0; void=0
for k,v in L.items():
    r=v['last']; m=RES.get(r['ticker'])
    if not m or m['status']!='finalized' or m['result'] not in ('yes','no'):
        if m and m['result']=='scalar': void+=1
        else: pend+=1
        continue
    y=1 if m['result']==r['side'] else 0
    p=r.get('cal_p') if r.get('cal_p') is not None else r.get('model_p')
    ask=r['ask']; bid=r.get('bid')
    mid=(ask+bid)/2 if bid is not None and bid>0 and ask-bid<=0.30 else None
    rows.append(dict(sport=r['sport'],market=r['market'],side=r['side'],game=r['game_id'],p=p,raw=r.get('model_p'),ask=ask,mid=mid,y=y,ticker=r['ticker'],first_ask=v['first']['ask'],tip=r['tip']))
print('scored',len(rows),'pending',pend,'void',void)
def clip(x): return min(max(x,.001),.999)
def brier(p,y): return (p-y)**2
def ll(p,y): p=clip(p); return -(y*math.log(p)+(1-y)*math.log(1-p))
def boot(rs,f,B=2000,seed=20261203):
    g=collections.defaultdict(list)
    for r in rs: g[r['game']].append(r)
    ks=list(g); 
    if len(ks)<5: return None
    rng=random.Random(seed); out=[]
    for _ in range(B):
        s=[x for k in (rng.choice(ks) for _ in ks) for x in g[k]]
        out.append(f(s))
    out.sort(); return [out[int(.025*B)],out[int(.975*B)]]
def mean(f,rs): return sum(f(r) for r in rs)/len(rs)
def summ(rs):
    if not rs: return None
    d=lambda s:mean(lambda r:brier(r['p'],r['y'])-brier(r['ask'],r['y']),s)
    dl=lambda s:mean(lambda r:ll(r['p'],r['y'])-ll(r['ask'],r['y']),s)
    o=dict(n=len(rs),games=len({r['game'] for r in rs}),hit=mean(lambda r:r['y'],rs),mean_p=mean(lambda r:r['p'],rs),mean_ask=mean(lambda r:r['ask'],rs),
      brier_model=mean(lambda r:brier(r['p'],r['y']),rs),brier_ask=mean(lambda r:brier(r['ask'],r['y']),rs),d_brier=d(rs),d_brier_ci=boot(rs,d),
      d_ll=dl(rs),d_ll_ci=boot(rs,dl))
    mm=[r for r in rs if r['mid'] is not None]
    if mm:
        o['mid_n']=len(mm); o['mean_mid']=mean(lambda r:r['mid'],mm)
        dm=lambda s:mean(lambda r:brier(r['p'],r['y'])-brier(r['mid'],r['y']),s)
        o['d_brier_vs_mid']=dm(mm); o['d_brier_vs_mid_ci']=boot(mm,dm)
    return o
out={'fetched_at':R['fetched_at_pt'],'scored':len(rows),'pending_unfinalized':pend,'void_scalar':void,'segments':{}}
def add(name,rs): out['segments'][name]=summ(rs)
add('ALL',rows)
for sp in sorted({(r['sport'],r['market']) for r in rows}):
    a=[r for r in rows if (r['sport'],r['market'])==sp]; add('%s/%s'%sp,a)
    for sd in ('yes','no'): add('%s/%s/%s'%(sp+(sd,)),[r for r in a if r['side']==sd])
    add('%s/%s p>=.75'%sp,[r for r in a if r['p']>=.75])
    add('%s/%s p>=.85'%sp,[r for r in a if r['p']>=.85])
# reliability bands on model p (all sports)
for lo,hi in [(.5,.7),(.7,.8),(.8,.85),(.85,.9),(.9,.95),(.95,1.01)]:
    a=[r for r in rows if lo<=r['p']<hi]; add('band p %.2f-%.2f'%(lo,hi),a)
for lo,hi in [(.5,.7),(.7,.8),(.8,.85),(.85,.9),(.9,.95),(.95,1.01)]:
    a=[r for r in rows if lo<=r['ask']<hi]; add('band ask %.2f-%.2f'%(lo,hi),a)
json.dump(out,open('dec09_scoring_results.json','w'),indent=1)
json.dump(rows,open('dec09_scored_rows.json','w'))
def f(x): return '' if x is None else ('%.4f'%x)
md=['| segment | n / games | hit | mean p | mean ask | model-ask Brier [CI] | model-ask LL [CI] | model-mid Brier [CI] |','|---|---|---|---|---|---|---|---|']
for k,s in out['segments'].items():
    if not s: continue
    ci=lambda c:'' if not c else '[%s, %s]'%(f(c[0]),f(c[1]))
    md.append('| %s | %d / %d | %.3f | %.3f | %.3f | %s %s | %s %s | %s %s |'%(k,s['n'],s['games'],s['hit'],s['mean_p'],s['mean_ask'],f(s['d_brier']),ci(s['d_brier_ci']),f(s['d_ll']),ci(s['d_ll_ci']),f(s.get('d_brier_vs_mid')),ci(s.get('d_brier_vs_mid_ci'))))
open('segments_table.md','w').write('\n'.join(md)+'\n'); print('\n'.join(md))
