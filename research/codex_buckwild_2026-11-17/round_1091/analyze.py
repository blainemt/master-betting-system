#!/usr/bin/env python3
"""Exposed R817 pregame price-only diagnostic; never loads settlement data."""
from decimal import Decimal as D, ROUND_CEILING
from pathlib import Path
import hashlib, json, statistics, subprocess

ROOT = Path(__file__).resolve().parents[3]
SRC = '699ed7d28:research/codex_buckwild_2026-11-17/round_817/capture.json'
def decimal(x): return D(str(x))
def fee(p): return (D('0.07')*p*(1-p)*100).to_integral_value(rounding=ROUND_CEILING)/100
def summarize(xs):
    if not xs: return {'n':0,'mean':None,'median':None,'min':None,'max':None}
    return {'n':len(xs),'mean':float(sum(xs)/len(xs)),'median':float(statistics.median(xs)),'min':float(min(xs)),'max':float(max(xs))}

def main():
    assert fee(D('0.5'))==D('0.02')
    assert fee(D('0.2'))==D('0.02')
    assert fee(D('0'))==D('0')
    assert (D('0.01')*100).to_integral_value(rounding=ROUND_CEILING)/100 == D('0.01')
    assert (D('0.01000001')*100).to_integral_value(rounding=ROUND_CEILING)/100 == D('0.02')
    for w,s in ((0,0),(1,0),(1,1)):
        assert w+(1-s)==1+(w-s)
    raw=subprocess.check_output(['git','show',SRC],cwd=ROOT)
    capture=json.loads(raw,parse_float=D)
    rows=capture['selected']
    assert not capture['errors'] and len(rows)==42==capture['counts']['selected_games']
    ids=set(); groups={'<=3.5':[], '(3.5,7.5]':[], '(7.5,12.5]':[], '>12.5':[]}
    sizes={1:[],10:[],100:[]}; all_h=[]
    for row in rows:
        assert row['game_id'] not in ids; ids.add(row['game_id'])
        a=decimal(row['winner_ask']); b=decimal(row['spread_no_ask_inferred']); bid=decimal(row['spread_yes_bid'])
        assert 0<a<1 and 0<b<1 and abs(b+bid-1)<D('0.00000001')
        margin=1-a-b-fee(a)-fee(b)
        assert abs(margin-decimal(row['margin']))<D('0.00000001')
        hurdle=-margin
        assert hurdle>=0
        strike=decimal(row['strike'])
        assert strike>0
        label='<=3.5' if strike<=D('3.5') else '(3.5,7.5]' if strike<=D('7.5') else '(7.5,12.5]' if strike<=D('12.5') else '>12.5'
        groups[label].append(hurdle); all_h.append(hurdle)
        size=min(decimal(row['size_winner_ask']),decimal(row['size_spread_bid']))
        assert size>0
        for threshold in sizes:
            if size>=threshold: sizes[threshold].append(hurdle)
    out={'source':SRC,'source_sha256':hashlib.sha256(raw).hexdigest(),'selected_games':len(rows),'overall_hurdle':summarize(all_h),'by_spread_strike':{k:summarize(v) for k,v in groups.items()},'by_min_displayed_size':{str(k):summarize(v) for k,v in sizes.items()},'all_stored_margins_reproduced':True,'settlements_accessed':False,'inference':'exposed price diagnostic only; inferred NO depth, sequential quotes, no actual fills'}
    Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps(out,indent=2,sort_keys=True))
if __name__=='__main__':main()
