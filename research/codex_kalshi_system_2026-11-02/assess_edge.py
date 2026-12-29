#!/usr/bin/env python3
"""Read a prospective paper/fill ledger; print promotion evidence, never trade.

Input JSON array or JSONL, one original filled/observed paper decision per row.
See REPORT.md for the ledger schema. A positive bootstrap interval from a few
dates never passes the minimum-date, event, coverage, or fill-evidence gates.
"""
import argparse
from collections import Counter
from datetime import timedelta
import json
import math
from pathlib import Path
import numpy as np
from common import HERE, stamp, number


def cluster_ci(rows, num, den, draws=10000):
    by={}
    for r in rows:
        a=by.setdefault(r['night'],[0.,0.]);a[0]+=num(r);a[1]+=den(r)
    if len(by)<2:
        return None
    values=np.array(list(by.values()))
    ix=np.random.default_rng(20261102).integers(0,len(by),(draws,len(by)))
    sums=values[ix].sum(1);v=sums[:,0]/np.maximum(1e-12,sums[:,1])
    return [float(x) for x in np.quantile(v,[.025,.975])]


def assess(rows,policy):
    accepted=[];excluded=Counter();seen=set()
    for r in sorted(rows,key=lambda r:str(r.get('entered_at',''))):
        entered,start,quote,forecast=map(stamp,[r.get('entered_at'),r.get('start_utc'),r.get('quote_at'),r.get('forecast_at')])
        nums=[r.get(k) for k in ['contracts','outlay','payout','model_p']]
        if not all(number(v) for v in nums) or r['contracts']<=0 or r['outlay']<=0 or not 0<r['model_p']<1 or r['payout']<0:
            excluded['invalid_numeric_fields']+=1;continue
        if not entered or not start or not quote or not forecast or not forecast<=entered<start or not quote<=entered or (entered-quote).total_seconds()>300:
            excluded['invalid_pregame_time_evidence']+=1;continue
        settled=stamp(r.get('settled_at'))
        if r.get('result') not in ('win','loss') or not settled or settled<start or r.get('decision_locked') is not True:
            excluded['pending_void_or_unlocked_decision']+=1;continue
        if not r.get('ticker') or not r.get('event_id') or r.get('side') not in ('yes','no') or not r.get('policy_hash'):
            excluded['missing_identity']+=1;continue
        if abs(r['payout']-(r['contracts'] if r['result']=='win' else 0))>1e-6:
            excluded['not_binary_hold_to_settlement_payout']+=1;continue
        key=(r['ticker'],r['side'])
        if key in seen:
            excluded['duplicate_contract']+=1;continue
        seen.add(key)
        r=dict(r,night=entered.astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat())
        accepted.append(r)
    n=len(accepted);outlay=sum(r['outlay'] for r in accepted)
    clv=[]
    for r in accepted:
        t=stamp(r.get('close_at'));start=stamp(r['start_utc'])
        if number(r.get('close_fair')) and 0<r['close_fair']<1 and t and stamp(r['entered_at'])<t<start and (start-t).total_seconds()<=900 and r.get('close_contract')==r['ticker']+':'+r['side']:
            clv.append(r)
    roi=(sum(r['payout'] for r in accepted)/outlay-1) if outlay else None
    roi_ci=cluster_ci(accepted,lambda r:r['payout']-r['outlay'],lambda r:r['outlay'])
    value_ci=cluster_ci(clv,lambda r:r['close_fair']-r['outlay']/r['contracts'],lambda r:1)
    calibration=abs(sum((r['result']=='win')-r['model_p'] for r in accepted)/n) if n else None
    coverage=len(clv)/n if n else 0.
    events=len({r['event_id'] for r in accepted});dates=len({r['night'] for r in accepted})
    g=policy['validation_gate'];reasons=[]
    checks={
        'fewer_than_500_settled':n>=g['minimum_settled_bets_per_segment'],
        'fewer_than_200_events':events>=g['minimum_distinct_events'],
        'fewer_than_60_dates':dates>=g['minimum_distinct_dates'],
        'closing_coverage_below_80pct':coverage>=g['minimum_valid_close_coverage'],
        'net_ROI_lower_interval_not_positive':roi_ci is not None and roi_ci[0]>0,
        'net_close_value_lower_interval_not_positive':value_ci is not None and value_ci[0]>0,
        'selected_calibration_error_above_3pp':calibration is not None and calibration<=.03,
        'policy_changed_or_missing':len({r['policy_hash'] for r in accepted})==1,
        'mixed_segments':len({r.get('segment') for r in accepted})==1 and all(r.get('segment') for r in accepted),
        'maker_fill_evidence_missing':all(r.get('order_type')!='maker' or r.get('fill_evidence')=='actual_timestamped_fill' for r in accepted),
        'combo_joint_validation_missing':all(r.get('order_type')!='combo' or r.get('joint_validation') is True for r in accepted),
        'unproven_execution_evidence':all(r.get('fill_evidence') in ('actual_timestamped_fill','taker_paper_observed_depth') for r in accepted)
    }
    reasons=[k for k,ok in checks.items() if not ok]
    return dict(eligible_settled=n,distinct_events=events,distinct_dates=dates,excluded=dict(excluded),
        roi=roi,roi_date_cluster_95=roi_ci,close_coverage=coverage,net_close_value_date_cluster_95=value_ci,
        selected_calibration_absolute_error=calibration,promotion_evidence_passed=not reasons,failed_gates=reasons,
        action='review for a new paper policy version at the next preregistered checkpoint' if not reasons else 'hold cash; continue prospective paper collection',
        warning='This evaluates evidence only. It does not modify policy.json, authorize orders, or correct multiple testing/optional stopping. Use a fresh fixed-policy period per segment.')


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('ledger',type=Path);args=ap.parse_args()
    raw=args.ledger.read_text().strip()
    rows=[] if not raw else json.loads(raw) if raw.startswith('[') else [json.loads(s) for s in raw.splitlines() if s.strip()]
    policy=json.loads((HERE/'policy.json').read_text())
    print(json.dumps(assess(rows,policy),indent=2,allow_nan=False))


if __name__=='__main__':
    main()
