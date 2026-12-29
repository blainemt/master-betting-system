#!/usr/bin/env python3
"""Separately preregistered full NBA game-line YES/NO watch; paper only."""
import argparse
import collections
import datetime as dt
import json
import math
import numpy as np
from scipy import stats
import watch

FAMILIES={'KXNBAGAME':'moneyline','KXNBASPREAD':'spread','KXNBATOTAL':'total','KXNBATEAMTOTAL':'team_total'}
WINDOWS={'discovery':('2026-11-25','2026-12-08','2026-12-09'),
         'validation':('2026-12-09','2026-12-22','2026-12-23')}

def valid(v):
    return isinstance(v,(int,float)) and math.isfinite(v) and 0<v<1

def bootstrap(grouped, statistic):
    keys=sorted(grouped)
    rng=np.random.default_rng(20261125)
    vals=[]
    for _ in range(2000):
        draw=rng.integers(0,len(keys),size=len(keys))
        v=statistic([grouped[keys[i]] for i in draw])
        if math.isfinite(v): vals.append(v)
    return [float(x) for x in np.percentile(vals,[2.5,97.5])] if vals else None

def cluster_test(grouped, xname, dname):
    vals=list(grouped.values()); g=len(vals)
    x=sum(r[xname] for r in vals); d=sum(r[dname] for r in vals)
    if g<30 or d<=0: return None,None
    estimate=x/d
    se=math.sqrt(sum((r[xname]-estimate*r[dname])**2 for r in vals)*g/(g-1))/d
    if se <= 1e-12 * max(1.0, abs(estimate)): return estimate, 1.0
    return estimate, float(2*stats.t.sf(abs(estimate/se),g-1))

def fee(p, rounded=False):
    f=.07*p*(1-p)
    return math.ceil(f*100-1e-12)/100 if rounded else f

def roi(records, side, stress=0, rounded=False):
    groups=collections.defaultdict(lambda:{'pnl':0.,'cost':0.})
    used=[]
    stressed_exclusions=0
    for r in records:
        yask=r['yes_ask']; ask=r.get(side+'_ask'); size=r.get(side+'_ask_size')
        if not(r.get('market_eligible') is True and valid(yask) and .80<=yask<=.97 and valid(ask) and valid(r.get(side+'_bid')) and r[side+'_bid']<=ask and isinstance(size,(int,float)) and size>=1): continue
        p=ask+stress
        if p>.99:
            stressed_exclusions+=1
            continue
        f=fee(p,rounded); win=int(r['result']==side)
        g=groups[r['event_id']]; g['pnl']+=win-p-f; g['cost']+=p+f
        used.append((win,ask,r.get(side+'_model_p')))
    est,p=cluster_test(groups,'pnl','cost')
    allcost=sum(x['cost'] for x in groups.values())
    raw=sum(x['pnl'] for x in groups.values())/allcost if allcost else None
    ci=bootstrap(groups,lambda v:sum(x['pnl'] for x in v)/sum(x['cost'] for x in v)) if len(groups)>=2 else None
    return {'contracts':len(used),'games':len(groups),'hits':sum(x[0] for x in used),'roi':raw,'ci95':ci,'p_two_sided':p,'stressed_price_exclusions':stressed_exclusions}

def loss(records):
    groups=collections.defaultdict(lambda:{'gain':0.,'n':0})
    yall=[]; mall=[]; kall=[]; aalls=[]
    for r in records:
        p=r.get('yes_model_p'); a=r.get('yes_ask'); b=r.get('yes_bid')
        if not(r.get('market_eligible') is True and valid(p) and valid(a) and valid(b) and b<=a): continue
        p=min(.999,max(.001,p))
        q=min(.999,max(.001,(a+b)/2)); y=int(r['result']=='yes')
        ll=lambda z: -(y*math.log(z)+(1-y)*math.log1p(-z))
        g=groups[r['event_id']];g['gain']+=ll(q)-ll(p);g['n']+=1
        yall.append(y);mall.append(p);kall.append(q);aalls.append(a)
    est,pval=cluster_test(groups,'gain','n')
    n=len(yall)
    ci=bootstrap(groups,lambda v:sum(x['gain'] for x in v)/sum(x['n'] for x in v)) if len(groups)>=2 else None
    return {'contracts':n,'games':len(groups),'hits':sum(yall),'model_logloss':float(np.mean([-(y*math.log(x)+(1-y)*math.log1p(-x)) for y,x in zip(yall,mall)])) if n else None,
            'mid_logloss':float(np.mean([-(y*math.log(x)+(1-y)*math.log1p(-x)) for y,x in zip(yall,kall)])) if n else None,
            'ask_logloss':float(np.mean([-(y*math.log(min(.999,max(.001,x)))+(1-y)*math.log1p(-min(.999,max(.001,x)))) for y,x in zip(yall,aalls)])) if n else None,
            'model_calibration_hit_minus_p':float(np.mean(yall)-np.mean(mall)) if n else None,
            'mid_calibration_hit_minus_p':float(np.mean(yall)-np.mean(kall)) if n else None,
            'ask_calibration_hit_minus_p':float(np.mean(yall)-np.mean(aalls)) if n else None,
            'gain_mid_minus_model':sum(x['gain'] for x in groups.values())/n if n else None,'ci95':ci,'p_two_sided':pval}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('cohort',choices=list(WINDOWS));args=ap.parse_args()
    start,end,allowed=WINDOWS[args.cohort]
    if args.cohort == 'validation':
        raise SystemExit('Validation is locked: a discovery pass must be independently verified first.')
    if dt.datetime.now(watch.PT)<dt.datetime.combine(dt.date.fromisoformat(allowed), dt.time(12), tzinfo=watch.PT):
        raise SystemExit('Cohort window has not closed; no interim results.')
    grades={r['ticker']:r for r in watch.read(watch.HERE/'grades.jsonl')}
    rows=[]; missing=0
    for r in watch.read('forecasts.jsonl'):
        if not start<=r['game_date_pt']<=end: continue
        g=grades.get(r['ticker'])
        if not g or g.get('event_id')!=r['event_id'] or g.get('result') not in ('yes','no'):
            missing+=1;continue
        rows.append({**r,'result':g['result']})
    tests=[]
    for series,fam in FAMILIES.items():
        subset=[r for r in rows if r['series']==series]
        for side in ('yes','no'):
            item=roi(subset,side)
            item['stress_plus_1c']=roi(subset,side,.01)
            item['rounded_fee']=roi(subset,side,rounded=True)
            tests.append({'name':fam+'_'+side+'_roi',**item})
        tests.append({'name':fam+'_logloss',**loss(subset)})
    # One preregistered family of 12, including untestable p=1.
    ps=[t['p_two_sided'] if t['p_two_sided'] is not None else 1. for t in tests]
    order=sorted(range(len(ps)),key=ps.__getitem__); qs=[1.]*len(ps); running=1.
    for rank in range(len(order),0,-1):
        idx=order[rank-1];running=min(running,ps[idx]*len(ps)/rank);qs[idx]=running
    for t,q in zip(tests,qs): t['bh_q']=q
    print(json.dumps({'cohort':args.cohort,'planned_test_count':12,'eligible_test_count':sum(t['p_two_sided'] is not None for t in tests),'unresolved_or_invalid_outcome_forecasts':missing,'multiplicity_caveat':'BH over 12 only; the separate 24-test companion family requires broader control before promotion.','results':tests},indent=2,allow_nan=False))

if __name__=='__main__': main()
