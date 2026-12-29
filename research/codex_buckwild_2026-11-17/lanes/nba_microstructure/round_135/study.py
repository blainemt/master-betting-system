#!/usr/bin/env python3
import collections, hashlib, json, math, subprocess
from pathlib import Path
import numpy as np
from scipy.stats import ttest_1samp
P=Path(__file__).resolve().parent
ROOT=Path('/workspace/master-betting')
for name in ('PREREG.md','COACH_PROMPTS.md'):
    rel=(P/name).relative_to(ROOT)
    assert subprocess.check_output(['git','show',f'923f2bde8:{rel}'],cwd=ROOT)==(P/name).read_bytes()
src=P.parent/'round_125/results.json'; raw=src.read_bytes(); doc=json.loads(raw)
def fee(p): return .07*p*(1-p)
def cost(p): return p+fee(p)
rows=[]; bad=collections.Counter(); seen=set()
for r in doc['rows']:
    try:
        date=r['date']; event=r['event']; cc=r['candles']
        if not '2025-11-04'<=date<='2026-01-28' or not event or len(cc)!=2: raise ValueError('identity_date_or_candles')
        if event in seen: raise ValueError('duplicate_event')
        seen.add(event)
        for c in cc:
            for side in ('yes_bid','yes_ask'):
                q=c[side]; lo=float(q['low']); hi=float(q['high']); cl=float(q['close'])
                if not all(math.isfinite(v) and .01<=v<=.99 for v in (lo,hi,cl)) or not lo<=cl<=hi: raise ValueError('invalid_ohlc')
        rows.append(r)
    except (KeyError, TypeError, ValueError) as e: bad[str(e)]+=1

def route(c,side):
    q=c['yes_ask' if side=='YES' else 'yes_bid']
    if side=='YES': return (float(q['close']),float(q['low']),float(q['high']))
    return (1-float(q['close']),1-float(q['high']),1-float(q['low']))
def boot(a, clusters, seed):
    sums=collections.defaultdict(lambda:np.zeros(3))
    for x,k in zip(a,clusters): sums[k]+=np.array([x,1.,float(x>1e-12)])
    z=np.array(list(sums.values())); rng=np.random.default_rng(seed); out=[]
    for _ in range(50):
        ix=rng.integers(0,len(z),size=(100,len(z))); w=z[ix].sum(axis=1)
        out.extend(np.column_stack((w[:,0]/w[:,1],w[:,2]/w[:,1])))
    return np.quantile(np.array(out),[.025,.975],axis=0).T.tolist()
def adjust(ps,factor):
    n=len(ps); order=np.argsort(ps); out=[1.]*n; acc=1.
    for j in range(n-1,-1,-1):
        i=int(order[j]); acc=min(acc,factor*n*ps[i]/(j+1));out[i]=float(acc)
    return out
cells=[]; records=[]
for period,lo,hi in [('discovery','2025-11-04','2025-12-15'),('replay','2025-12-16','2026-01-28')]:
    subset=[r for r in rows if lo<=r['date']<=hi]
    for direction, sides in [('A_wins',('YES','NO')),('A_loses',('NO','YES'))]:
        rr=[]
        for r in subset:
            a,b=[route(c,s) for c,s in zip(r['candles'],sides)]
            chosen,other,choice=(a,b,'A') if cost(a[0])<=cost(b[0])+1e-12 else (b,a,'B')
            d=cost(other[1])-cost(chosen[2]); close=cost(other[0])-cost(chosen[0]); stressed=cost(other[1])-cost(chosen[2]+.01) if chosen[2]+.01<1 else None
            rr.append({'date':r['date'],'event':r['event'],'direction':direction,'period':period,'chosen':choice,'selected_close':chosen[0],'selected_high':chosen[2],'alternative_close':other[0],'alternative_low':other[1],'close_saving':close,'bound':d,'stressed_bound':stressed})
        records.extend(rr); n=len(rr); dates=sorted(set(x['date'] for x in rr)); z=np.array([x['bound'] for x in rr]); cell={'period':period,'direction':direction,'n':n,'dates':len(dates),'p':None}
        if n:
            st=[x['stressed_bound'] for x in rr if x['stressed_bound'] is not None]
            dm=np.array([np.mean([x['bound'] for x in rr if x['date']==date]) for date in dates])
            idx=len(cells); game=boot(z,[x['event'] for x in rr],1352026+2*idx); dateci=boot(z,[x['date'] for x in rr],1352027+2*idx)
            cell.update(mean_bound=float(z.mean()),min_bound=float(z.min()),max_bound=float(z.max()),positive=int(np.sum(z>1e-12)),zero=int(np.sum(np.abs(z)<=1e-12)),negative=int(np.sum(z< -1e-12)),mean_close_saving=float(np.mean([x['close_saving'] for x in rr])),game_mean_ci=game[0],game_positive_ci=game[1],date_mean_ci=dateci[0],date_positive_ci=dateci[1],equal_date_mean=float(dm.mean()),stress_n=len(st),stress_excluded=n-len(st),stress_mean=float(np.mean(st)) if st else None,chosen_A=sum(x['chosen']=='A' for x in rr))
            if n>=20 and len(dates)>=8 and np.std(dm,ddof=1)>1e-12:
                p=float(ttest_1samp(dm,0).pvalue)
                if math.isfinite(p): cell['p']=p
        cells.append(cell)
ps=[c['p'] if c['p'] is not None else 1. for c in cells]
for c,b,y in zip(cells,adjust(ps,1),adjust(ps,sum(1/i for i in range(1,5)))):c.update(bh_q=b,by_q=y)
out={'prereg_commit':'923f2bde8','source_sha256':hashlib.sha256(raw).hexdigest(),'inherited_source_games':doc['source_games'],'inherited_eligible_games':doc['eligible_games'],'inherited_exclusions':doc['exclusions'],'target_rows':len(doc['rows']),'excluded':dict(bad),'eligible_games':len(rows),'planned_tests':4,'estimable_tests':sum(c['p'] is not None for c in cells),'cells':cells,'records':records}
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='records'},indent=2))
