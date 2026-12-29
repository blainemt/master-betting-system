#!/usr/bin/env python3
"""Fit frozen-offset logistic ridge on explicitly admitted historical rows only.
Input is JSONL with pregame decision/tip/base/feature timestamps, verified label
availability, and the boolean exclusions below. Never pass forward/closed rows.
"""
import argparse
import datetime as dt
import json
import math
import statistics
from pathlib import Path
from zoneinfo import ZoneInfo

CUTOFF=dt.datetime(2026,12,3,tzinfo=ZoneInfo('America/Los_Angeles')).astimezone(dt.timezone.utc)
def ts(s):
    v=dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
    if v.tzinfo is None: raise ValueError('timezone required')
    return v.astimezone(dt.timezone.utc)
def fit(rows):
    result={}
    for factor in ('A1','A2','A3','A4'):
        for side in ('yes','no'):
            rs=[r for r in rows if r['factor']==factor and r['side']==side]
            key=f'{factor}_{side}'
            if len(rs)<2:
                result[key]={'status':'NOT_FITTED','n':len(rs),'reason':'insufficient eligible observations'};continue
            xs=[float(r['feature']) for r in rs]
            mu=statistics.fmean(xs); sd=statistics.pstdev(xs)
            if sd == 0:
                result[key]={'status':'NOT_FITTED','n':len(rs),'reason':'zero feature variance'};continue
            z=[(x-mu)/sd for x in xs]
            offsets=[math.log(float(r['base_p'])/(1-float(r['base_p']))) for r in rs]
            beta=0.0
            for _ in range(100):
                grad=beta;hess=1.0
                for zi,o,r in zip(z,offsets,rs):
                    eta=max(-35,min(35,o+beta*zi));p=1/(1+math.exp(-eta))
                    grad+=zi*(p-r['y']);hess+=zi*zi*p*(1-p)
                step=grad/hess;beta-=step
                if abs(step)<1e-12: break
            result[key]={'status':'FITTED','n':len(rs),'beta':beta,'mean':mu,'population_sd':sd}
    return result

def read_rows(path):
    out=[]
    with path.open() as f:
        for line in f:
            r=json.loads(line)
            if r.get('closed_or_embargoed') is not False or r.get('source_eligible') is not True:
                raise ValueError('unverified or forbidden training sample')
            tip=ts(r['tip_utc']);decision=ts(r['decision_at'])
            if not (decision <= tip-dt.timedelta(minutes=30) and tip<CUTOFF and ts(r['outcome_available_at'])<CUTOFF):
                raise ValueError('training window or decision lead violated')
            if any(ts(r[k])>decision for k in ('feature_at','base_at','quote_at')):
                raise ValueError('lookahead input')
            if r['factor'] not in ('A1','A2','A3','A4') or r['side'] not in ('yes','no'):
                raise ValueError('unknown factor or side')
            if r['y'] not in (0,1) or not 0<float(r['base_p'])<1 or not math.isfinite(float(r['feature'])):
                raise ValueError('invalid training value')
            out.append(r)
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    if dt.datetime.now(dt.timezone.utc)>=CUTOFF: raise SystemExit('fit deadline passed; do not overwrite frozen artifact')
    if a.output.exists(): raise SystemExit('refusing to overwrite any artifact')
    rows=read_rows(a.input); result=fit(rows)
    with a.output.open('x') as f: json.dump({'ridge_lambda':1.0,'coefficients':result},f,indent=2,allow_nan=False)
if __name__=='__main__':main()
