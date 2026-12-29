#!/usr/bin/env python3
"""Synthetic preflight library. No I/O; not an authorized cohort grader."""
import datetime as dt
import math
import random


def fee(p): return .07*p*(1-p)


def choose(p, h, a, stress=0):
    choices=[]
    for side, prob, ask, rank in (('home',p,h,0),('away',1-p,a,1)):
        price=ask+stress
        if 0 < price < 1:
            edge=prob-price-fee(price)
            if edge>0: choices.append((edge,-rank,side,price))
    return max(choices) if choices else None


def ll(y,p): return -(y*math.log(p)+(1-y)*math.log1p(-p))


def validate(rows):
    seen=set()
    for r in rows:
        day=r['date']
        if not isinstance(day,str) or dt.date.fromisoformat(day).isoformat()!=day: raise ValueError('invalid date')
        if not isinstance(r['game'],str) or not r['game'] or r['game'] in seen: raise ValueError('duplicate or missing game')
        seen.add(r['game'])
        if isinstance(r['y'],bool) or r['y'] not in (0,1): raise ValueError('nonbinary or void outcome')
        for k in ('home_ask','away_ask','p0','plus','minus'):
            v=r[k]
            if not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<v<1: raise ValueError('invalid probability')
        p=r['home_ask']/(r['home_ask']+r['away_ask'])
        if not math.isclose(p,r['p0'],rel_tol=1e-12,abs_tol=1e-12): raise ValueError('invalid normalized ask')
        for key,shift in (('plus',.15),('minus',-.15)):
            expected=1/(1+math.exp(-(math.log(p/(1-p))+shift)))
            if not math.isclose(expected,r[key],rel_tol=1e-12,abs_tol=1e-12): raise ValueError('invalid shift')


def summarize(rows, scenario, stress=0):
    if scenario not in ('plus','minus'): raise ValueError('invalid scenario')
    if not rows: return {'games':0,'selected':0,'roi':None}
    sums=dict(ll_gain_p0=0.,ll_gain_raw=0.,brier_gain_p0=0.,brier_gain_raw=0.,y=0.,forecast=0.,p0=0.,home_ask=0.,net=0.,cost=0.,ll_model=0.,ll_p0=0.,ll_raw=0.)
    selected=0
    for r in rows:
        y,p,p0,raw=r['y'],r[scenario],r['p0'],r['home_ask']
        sums['ll_model']+=ll(y,p);sums['ll_p0']+=ll(y,p0);sums['ll_raw']+=ll(y,raw)
        sums['ll_gain_p0']+=ll(y,p0)-ll(y,p)
        sums['ll_gain_raw']+=ll(y,raw)-ll(y,p)
        sums['brier_gain_p0']+=(y-p0)**2-(y-p)**2
        sums['brier_gain_raw']+=(y-raw)**2-(y-p)**2
        for k,v in (('y',y),('forecast',p),('p0',p0),('home_ask',raw)): sums[k]+=v
        side=choose(p,r['home_ask'],r['away_ask'],stress)
        if side:
            _,_,name,price=side
            sums['net']+=(y if name=='home' else 1-y)-price-fee(price)
            sums['cost']+=price; selected+=1
    n=len(rows)
    result={k:sums[k]/n for k in ('ll_gain_p0','ll_gain_raw','brier_gain_p0','brier_gain_raw','ll_model','ll_p0','ll_raw')}
    result.update(games=n,selected=selected,roi=sums['net']/sums['cost'] if sums['cost'] else None,
                  hit_minus_forecast=(sums['y']-sums['forecast'])/n,
                  hit_minus_p0=(sums['y']-sums['p0'])/n,
                  hit_minus_home_ask=(sums['y']-sums['home_ask'])/n)
    return result


def adjusted(ps):
    n=len(ps)
    if any(not 0<=p<=1 for p in ps): raise ValueError('invalid p')
    order=sorted(range(n),key=ps.__getitem__); out={}
    for name,factor in (('BH',1.),('BY',sum(1/i for i in range(1,n+1)))):
        a=[0.]*n; prev=1.
        for rank in range(n,0,-1):
            i=order[rank-1];prev=min(prev,ps[i]*n*factor/rank);a[i]=min(1.,prev)
        out[name]=a
    return out


def quantiles(values):
    v=sorted(values)
    def at(q):
        i=(len(v)-1)*q; lo=int(i);hi=min(lo+1,len(v)-1)
        return v[lo]+(v[hi]-v[lo])*(i-lo)
    return [at(.025),at(.975)] if v else None


def infer(rows,scenario,boot=10000,flips=20000,seed=146):
    validate(rows);groups={}
    for r in rows: groups.setdefault(r['date'],[]).append(r)
    dates=sorted(groups); result=dict(predictive_ci=None,roi_ci=None,stress_roi_ci=None,p_two_sided=None)
    if not dates: return result
    base=summarize(rows,scenario); stressed=summarize(rows,scenario,.01)
    # ROI gate counts dates containing selected legs, not merely all sample dates.
    base_days=sum(any(choose(r[scenario],r['home_ask'],r['away_ask']) for r in groups[d]) for d in dates)
    stress_days=sum(any(choose(r[scenario],r['home_ask'],r['away_ask'],.01) for r in groups[d]) for d in dates)
    pred_ok=len(rows)>=200 and len(dates)>=15
    roi_ok=base['selected']>=30 and base_days>=10
    stress_ok=stressed['selected']>=30 and stress_days>=10
    if pred_ok or roi_ok or stress_ok:
        rng=random.Random(seed); vals={k:[] for k in ('predictive_ci','roi_ci','stress_roi_ci')}
        for _ in range(boot):
            sample=[r for _ in dates for r in groups[rng.choice(dates)]]
            a,b=summarize(sample,scenario),summarize(sample,scenario,.01)
            vals['predictive_ci'].append(a['ll_gain_p0']);vals['roi_ci'].append(a['roi']);vals['stress_roi_ci'].append(b['roi'])
        for k,ok in (('predictive_ci',pred_ok),('roi_ci',roi_ok),('stress_roi_ci',stress_ok)):
            if ok and all(x is not None for x in vals[k]): result[k]=quantiles(vals[k])
    if pred_ok:
        effects=[sum(ll(r['y'],r['p0'])-ll(r['y'],r[scenario]) for r in groups[d]) for d in dates]
        observed=abs(sum(effects));rng=random.Random(seed);extreme=0
        for _ in range(flips):
            t=sum(x*(1 if rng.getrandbits(1) else -1) for x in effects)
            extreme+=abs(t)>=observed-1e-14
        result['p_two_sided']=(extreme+1)/(flips+1)
    return result


if __name__=='__main__': raise SystemExit('Synthetic-only library: no real-data CLI or authorized cohort loader.')
