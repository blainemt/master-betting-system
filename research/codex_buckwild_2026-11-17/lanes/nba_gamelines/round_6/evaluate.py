#!/usr/bin/env python3
"""Locked, offline evaluation of this round's own forward receipts only."""
import argparse, collections, datetime as dt, json, math
import numpy as np
from scipy import stats
import watch

FAMILIES={'KXNBAGAME':'moneyline','KXNBASPREAD':'spread','KXNBATOTAL':'total','KXNBATEAMTOTAL':'team_total'}

def valid(x): return isinstance(x,(float,int)) and math.isfinite(x) and 0 < x < 1

def fee(p,rounded=False):
    f=.07*p*(1-p)
    return math.ceil(f*100-1e-12)/100 if rounded else f

def loss(y,p):
    p=max(.001,min(.999,p))
    return -(y*math.log(p)+(1-y)*math.log1p(-p))

def cluster(groups, x, d):
    n=len(groups); total=sum(g[d] for g in groups.values())
    if not total: return {'estimate':None,'ci95':None,'p_two_sided':None}
    estimate=sum(g[x] for g in groups.values())/total
    if n<2: return {'estimate':estimate,'ci95':None,'p_two_sided':None}
    ordered=[groups[k] for k in sorted(groups)]; rng=np.random.default_rng(20261125)
    values=[]
    for _ in range(2000):
        draw=[ordered[i] for i in rng.integers(0,n,size=n)]
        denom=sum(g[d] for g in draw)
        if denom: values.append(sum(g[x] for g in draw)/denom)
    ci=[float(x) for x in np.percentile(values,[2.5,97.5])] if values else None
    if n<30: p=None
    else:
        se=math.sqrt(sum((g[x]-estimate*g[d])**2 for g in ordered)*n/(n-1))/total
        p=1. if se<=1e-12*max(1.,abs(estimate)) else float(2*stats.t.sf(abs(estimate/se),n-1))
    return {'estimate':estimate,'ci95':ci,'p_two_sided':p}

def selected(r,model,side):
    p=r.get(side+'_'+model+'_p');a=r.get(side+'_ask');b=r.get(side+'_bid');size=r.get(side+'_ask_size')
    return valid(p) and valid(a) and valid(b) and b<=a and isinstance(size,(int,float)) and math.isfinite(size) and size>=1 and p>a+fee(a)

def logtest(rows, model):
    gs=collections.defaultdict(lambda:{'diff':0.,'n':0})
    yy=[];pp=[];bb=[];mm=[];aa=[]
    for r in rows:
        p=r.get('yes_'+model+'_p'); b=r.get('yes_model_p'); ask=r.get('yes_ask');bid=r.get('yes_bid')
        if not (valid(p) and valid(b) and valid(ask) and valid(bid) and bid<=ask): continue
        mid=(ask+bid)/2;y=int(r['result']=='yes')
        g=gs[r['event_id']];g['diff']+=loss(y,p)-loss(y,b);g['n']+=1
        yy.append(y);pp.append(p);bb.append(b);mm.append(mid);aa.append(ask)
    n=len(yy)
    def mean(v): return sum(v)/n if n else None
    def ll(v): return mean([loss(y,p) for y,p in zip(yy,v)])
    return {'contracts':n,'games':len(gs),'hits':sum(yy),'challenger_logloss':ll(pp),'baseline_logloss':ll(bb),'mid_logloss':ll(mm),'ask_logloss':ll(aa),'challenger_calibration':mean([y-p for y,p in zip(yy,pp)]),'baseline_calibration':mean([y-p for y,p in zip(yy,bb)]),'mid_calibration':mean([y-p for y,p in zip(yy,mm)]),'ask_calibration':mean([y-p for y,p in zip(yy,aa)]),**cluster(gs,'diff','n')}

def roitest(rows,model,side,stress=0,rounded=False):
    gs=collections.defaultdict(lambda:{'pnl':0.,'cost':0.});n=hits=exclusions=0
    for r in rows:
        if not selected(r,model,side): continue
        p=r[side+'_ask']+stress
        if p>.99+1e-12: exclusions+=1;continue
        cost=p+fee(p,rounded);y=int(r['result']==side)
        g=gs[r['event_id']];g['pnl']+=y-cost;g['cost']+=cost;n+=1;hits+=y
    return {'contracts':n,'games':len(gs),'hits':hits,'stress_exclusions':exclusions,**cluster(gs,'pnl','cost')}

def evaluate(rows):
    out=[]
    for series,family in FAMILIES.items():
        sub=[r for r in rows if r['series']==series]
        for model in ('penalty','boost'):
            out.append({'name':family+'_'+model+'_logloss',**logtest(sub,model)})
            for side in ('yes','no'):
                out.append({'name':family+'_'+model+'_'+side+'_roi',**roitest(sub,model,side), 'plus_1c':roitest(sub,model,side,.01), 'rounded_fee':roitest(sub,model,side,0,True)})
    ps=[r['p_two_sided'] if r['p_two_sided'] is not None else 1. for r in out]
    order=sorted(range(len(ps)),key=ps.__getitem__);q=[1.]*len(ps);running=1.
    for rank in range(len(order),0,-1):
        i=order[rank-1];running=min(running,ps[i]*len(ps)/rank);q[i]=running
    for r,v in zip(out,q): r['bh_q']=v
    return out

def main():
    ap=argparse.ArgumentParser();ap.add_argument('cohort',choices=('discovery','validation'));a=ap.parse_args()
    if a.cohort=='validation': raise SystemExit('Validation locked pending independent discovery verification.')
    if dt.datetime.now(watch.PT)<dt.datetime(2026,12,9,12,tzinfo=watch.PT): raise SystemExit('Discovery locked until 2026-12-09 12:00 PT; no interim outcome access.')
    forecasts=watch.read('forecasts.jsonl');grades=watch.read('grades.jsonl')
    gs={r['ticker']:r for r in grades if r.get('result') in ('yes','no')}
    eligible=[];unsettled=0
    for r in forecasts:
        if not '2026-11-25'<=r.get('game_date_pt','')<='2026-12-08': continue
        flags=r.get('recent_flags',{})
        if r.get('market_eligible') is not True or not any(flags.get(s,{}).get('flag')==1 for s in ('home','away')): continue
        grade=gs.get(r['ticker'])
        if not grade or grade.get('event_id')!=r['event_id']: unsettled+=1;continue
        eligible.append({**r,'result':grade['result']})
    tests=evaluate(eligible)
    print(json.dumps({'cohort':a.cohort,'settled_eligible_contracts':len(eligible),'unresolved_eligible_contracts':unsettled,'planned':24,'computed':sum(x['p_two_sided'] is not None for x in tests),'results':tests},indent=2,allow_nan=False))
if __name__=='__main__': main()
