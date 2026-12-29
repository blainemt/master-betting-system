#!/usr/bin/env python3
"""Descriptive arithmetic on the published R141 quote, never accesses a receipt or outcome."""
import json, math
from pathlib import Path

HERE = Path(__file__).resolve().parent
source = HERE.parent / 'round_141' / 'REPORT.md'
s = source.read_text()
assert '54¢ and size 330' in s and '18¢ and size 6' in s and '82¢ NO ask with size 6' in s

def fee(x): return 0.07*x*(1-x)
def poisson_at_least_two(mean): return 1-math.exp(-mean)*(1+mean)
def inverse(p):
    left,right=0.0,100.0
    for _ in range(200):
        mid=(left+right)/2
        if poisson_at_least_two(mid)<p: left=mid
        else: right=mid
    return (left+right)/2

def compute(yes, no):
    yc,nc=yes+fee(yes),no+fee(no)
    no_yes_bound=1-nc
    return {'yes_ask':yes,'no_ask':no,'yes_fee_proxy':fee(yes),'no_fee_proxy':fee(no),
       'yes_break_even_probability':yc,'no_break_even_probability':nc,
       'yes_probability_upper_bound_for_no':no_yes_bound,
       'neither_profitable_yes_probability_band': [no_yes_bound,yc],
       'band_width_percentage_points':100*(yc-no_yes_bound),
       'poisson_2plus_mean_for_yes_break_even':inverse(yc),
       'poisson_2plus_mean_for_no_break_even':inverse(no_yes_bound)}

out={'source':'../round_141/REPORT.md','source_quote':'published apparent YES ask 0.54 size 330; YES bid 0.18 size 6; inferred NO ask 0.82 size 6',
     'binary_complement_required':True,'terms_and_side_quote_freshness':'unverified','results':{'as_published':compute(.54,.82),'plus_one_cent_each':compute(.55,.83)},
     'caveats':['Both displayed sizes and NO inference are as reported, not verified execution.', 'Fee is an unrounded per-contract proxy, not guaranteed account-specific fee.', 'Poisson model is an illustration, not a player forecast.','No target outcomes or raw sealed receipts read.']}
(HERE/'quote_arithmetic.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out['results'],indent=2))
