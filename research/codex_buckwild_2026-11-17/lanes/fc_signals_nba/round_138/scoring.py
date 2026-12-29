"""Offline arithmetic only: caller must independently authenticate every input.

This module cannot validate source custody, timing, mapping or executability.
It reads no files and makes no network requests.
"""
from collections import defaultdict
from math import isfinite, log
from random import Random


def _clip(p): return min(.999, max(.001, p))
def _ll(p, y):
    p = _clip(p)
    return -(y * log(p) + (1-y) * log(1-p))


def score(row):
    if row.get('y') not in (0, 1) or isinstance(row.get('y'), bool):
        raise ValueError('non-binary outcome')
    if not all(isinstance(row.get(k),str) and row[k] for k in ('game','ticker')):
        raise ValueError('missing identity')
    for side in ('consensus', 'opposite'):
        b, a, size = (row.get(side+'_'+k) for k in ('bid', 'ask', 'size'))
        if any(not isinstance(x,(int,float)) or isinstance(x,bool) or not isfinite(x) for x in (b,a,size)) or not (0 <= b <= a <= .99 and size >= 1):
            raise ValueError('invalid quote')
    cb, ca, ob, oa = (row[x] for x in ('consensus_bid','consensus_ask','opposite_bid','opposite_ask'))
    if abs(cb+oa-1)>1e-9 or abs(ob+ca-1)>1e-9:
        raise ValueError('incoherent binary book')
    mid=(cb+ca)/2
    if not 0 < mid < 1: raise ValueError('invalid midpoint')
    y=row['y']; out={}
    for name, delta, hit, ask in [('follow',.03,y,ca),('fade',-.03,1-y,oa)]:
        p=_clip(mid+delta); stress=ask+.01
        out[name]=dict(log_gain=_ll(mid,y)-_ll(p,y),brier_gain=(mid-y)**2-(p-y)**2,
          net=hit-ask-.07*ask*(1-ask), stressed_net=hit-stress-.07*stress*(1-stress),
          prediction=p,market=mid,outcome=y,model_ll=_ll(p,y),market_ll=_ll(mid,y),model_brier=(p-y)**2,market_brier=(mid-y)**2,ask_ll=_ll(ca,y),bought_hit=hit,bought_mid=mid if name=='follow' else 1-mid,ask=ask)
    return out


def by_adjust(ps):
    if any(not 0 <= p <= 1 for p in ps): raise ValueError('invalid p')
    n=len(ps); order=sorted(range(n),key=lambda i:ps[i]); h=sum(1/i for i in range(1,n+1)); out=[0.]*n; v=1.
    for j in range(n-1,-1,-1):
        v=min(v, ps[order[j]]*n*h/(j+1)); out[order[j]]=min(1.,v)
    return out


def _quantile(xs,q):
    xs=sorted(xs); t=(len(xs)-1)*q; i=int(t)
    return xs[i]+(xs[min(i+1,len(xs)-1)]-xs[i])*(t-i)


def _cluster_stats(groups,key,rng):
    vals=[[r[key] for r in group] for group in groups]; n=len(vals); denom=sum(map(len,vals)); totals=[sum(v) for v in vals]
    point=sum(totals)/denom
    samples=[]
    for _ in range(2000):
        indexes=[rng.randrange(n) for i in range(n)]
        samples.append(sum(totals[i] for i in indexes)/sum(len(vals[i]) for i in indexes))
    extreme=sum(abs(sum(t*(1 if rng.randrange(2) else -1) for t in totals)/denom)>=abs(point)-1e-15 for _ in range(10000))
    return dict(estimate=point,ci95=[_quantile(samples,.025),_quantile(samples,.975)],p_two_sided=(extreme+1)/10001)


def summarize(rows):
    """Assumes independent games and sign-exchangeability under the null."""
    groups=defaultdict(lambda:{'follow':[],'fade':[]}); seen=set()
    for row in rows:
        ident=(row.get('game'),row.get('ticker'))
        if ident in seen: raise ValueError('duplicate contract')
        seen.add(ident); scored=score(row)
        for d in ('follow','fade'): groups[row['game']][d].append(scored[d])
    if len(groups)<2: raise ValueError('at least two games required')
    out=dict(games=len(groups),contracts=len(seen),directions={}); tests=[]; rng=Random(138)
    for d in ('follow','fade'):
        cases=[g[d] for g in groups.values()]; flat=[r for g in cases for r in g]
        mean=lambda k:sum(r[k] for r in flat)/len(flat)
        item=dict(mean_prediction=mean('prediction'),mean_market=mean('market'),mean_outcome=mean('outcome'),mean_ask=mean('ask'),hit_minus_bought_mid=mean('bought_hit')-mean('bought_mid'))
        for k in ('model_ll','market_ll','model_brier','market_brier','ask_ll'): item[k]=mean(k)
        for k in ('log_gain','net','stressed_net','brier_gain'): item[k]=_cluster_stats(cases,k,rng)
        item['roi_on_cost']=item['net']['estimate']/item['mean_ask'] if item['mean_ask'] else None
        item['stressed_roi_on_cost']=item['stressed_net']['estimate']/(item['mean_ask']+.01)
        tests.extend([item['log_gain'],item['net']]); out['directions'][d]=item
    for item,q in zip(tests,by_adjust([t['p_two_sided'] for t in tests])): item['by_q']=q
    out['primary_m']=len(tests)
    return out
