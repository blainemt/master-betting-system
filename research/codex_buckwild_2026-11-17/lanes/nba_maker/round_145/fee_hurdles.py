#!/usr/bin/env python3
"""Outcome-blind descriptive hurdles from already exposed R140 quote intentions."""
import hashlib
import json
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_140' / 'cohort.json'
ALLOWED = {'ask_cents','ask_size','bid_cents','censor','depth_bucket','fee_stress_saving','first_end','first_through_seconds','game','mid_cents','own_size','paper_bid_cents','path','plus1_saving','rule','saving','side','through','ticker'}


def hurdle(ask, price, factor):
    p = price / 100
    return (ask-price)/100 - factor*p*(1-p)


def checked(row):
    if set(row) != ALLOWED:
        raise ValueError('unexpected intention schema')
    bid, ask, mid, price = (D(str(row[k])) for k in ('bid_cents','ask_cents','mid_cents','paper_bid_cents'))
    if not all(v.is_finite() for v in (bid, ask, mid, price)):
        raise ValueError('nonfinite quote')
    if not all(v == v.to_integral_value() for v in (bid,ask,price)):
        raise ValueError('noncent quote')
    if not (1 <= bid < ask <= 99 and mid == (bid+ask)/2 and 1 <= price < ask and price <= mid):
        raise ValueError('invalid quote or intention')
    if row['side'] not in ('yes','no') or row['rule'] not in ('mid','mid-1','mid-2','bid+1'):
        raise ValueError('unknown side or rule')
    return bid, ask, mid, price


def summarize(values):
    if not values:
        return {'n': 0}
    c = Counter('positive' if x>0 else 'negative' if x<0 else 'zero' for x in values)
    n=len(values)
    return {'n':n, 'positive':c['positive'], 'zero':c['zero'], 'negative':c['negative'],
            'positive_fraction':float(D(c['positive'])/n),
            'mean_cents':float(sum(values)*100/n), 'median_cents':float(median(values)*100),
            'min_cents':float(min(values)*100), 'max_cents':float(max(values)*100)}


def main():
    raw=SOURCE.read_bytes()
    cohort=json.loads(raw)
    if cohort.get('outcomes_accessed') is not False:
        raise ValueError('outcome-access marker missing or true')
    rows=cohort['intentions']
    buckets={name:[] for name in ('zero','maker_m1','fee_007','fee_007_plus1')}
    groups=set(); games=set(); cells=Counter()
    for row in rows:
        bid,ask,mid,price=checked(row)
        groups.add((row['ticker'],row['side'],str(price))); games.add(row['game']); cells[(row['side'],row['rule'],row['depth_bucket'])]+=1
        for name, factor in [('zero',D('0')),('maker_m1',D('0.0175')),('fee_007',D('0.07'))]:
            buckets[name].append(hurdle(ask,price,factor))
        p1=price+1
        if p1 < ask and p1 <= mid and p1 <= 99:
            buckets['fee_007_plus1'].append(hurdle(ask,p1,D('0.07')))
    summary={name:summarize(vals) for name,vals in buckets.items()}
    result={'source_sha256':hashlib.sha256(raw).hexdigest(), 'labels':len(rows), 'games':len(games), 'distinct_ticker_side_price_groups':len(groups), 'fixed_cell_slots':16, 'nonempty_cells':len(cells), 'economic_tests':0, 'quantities':[1,10,100], 'quantities_note':'Identical per-contract results in all listed quantities: these are deliberately unrounded fee sensitivities.', 'summary':summary, 'plus1_excluded':len(rows)-len(buckets['fee_007_plus1'])}
    (HERE/'fee_hurdles.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__ == '__main__':
    main()
