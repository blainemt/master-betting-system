#!/usr/bin/env python3
"""R800 published example only; no cohort, receipt, price API or outcome reads."""
import json, math
from pathlib import Path

def logit(p): return math.log(p/(1-p))
def logistic(x): return 1/(1+math.exp(-x))
def yes(q,d): return max(.01,min(.99,logistic(logit(q)-d/7)))
def main():
    bid,ask,upper_no=.03,.99,.59
    midpoint=(bid+ask)/2
    # R800 published 66.25% NO rounded. Five points reproduces it to rounding;
    # this is a numerical illustration, not an independently read strike.
    d=5
    reported_no=.6625
    no=lambda q:1-yes(q,d)
    q_threshold=logistic(logit(1-upper_no-.05)+d/7)
    assert round(no(midpoint),4)==reported_no
    assert no(bid)-upper_no>.05 and no(ask)-upper_no<.05
    assert abs(no(q_threshold)-upper_no-.05)<1e-12
    # Function strictly decreases with an increasing lower-rung anchor.
    assert all(no(a)>no(b) for a,b in zip([.03,.2,.4,.6,.8],[.2,.4,.6,.8,.99]))
    result={'source':'R800 published pregame report, no target cohort or outcome read', 'anchor_bid':bid,'anchor_ask':ask,'anchor_mid':midpoint,'assumed_strike_gap_points':d,'reported_no_rounded':reported_no,'upper_no_ask':upper_no,'no_forecast_if_anchor_bid':no(bid),'no_forecast_if_anchor_mid':no(midpoint),'no_forecast_if_anchor_ask':no(ask),'screen_margin_bid_anchor':no(bid)-upper_no,'screen_margin_mid_anchor':no(midpoint)-upper_no,'screen_margin_ask_anchor':no(ask)-upper_no,'anchor_for_exact_five_pp_screen':q_threshold,'interpretation':'Mechanical sensitivity, not confidence intervals, fair-value bounds, execution or validated probabilities.'}
    path=Path(__file__).with_name('sensitivity.json')
    with path.open('x') as f: json.dump(result,f,indent=2,sort_keys=True); f.write('\n')
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__': main()
