#!/usr/bin/env python3
"""Pre-outcome price arithmetic for the four previously exposed R139 books."""
import json, math
from pathlib import Path
HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_139' / 'capture_summary.json'

def logit(p):
    return math.log(p / (1.0 - p))

def expit(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)

def hurdle(q, ask, stress=0.0):
    if not 0 < q < 1 or not 0 < ask < 1 or stress < 0:
        raise ValueError('invalid input')
    a = ask + stress
    if a >= 1:
        return None
    cost = a + 0.07 * a * (1-a)
    return None if cost >= 1 else logit(cost) - logit(q)

def main():
    raw = json.loads(SOURCE.read_text())['selected']
    assert len(raw) == 4
    out=[]
    for row in raw:
        yes, no = row['yes_ask'], row['no_ask']
        q = yes/(yes+no)
        item={'ticker':row['ticker'], 'yes_ask':yes, 'no_ask':no, 'q':q}
        for side, base, price in [('yes',q,yes),('no',1-q,no)]:
            for tag, stress in [('base',0),('stress',0.01)]:
                h=hurdle(base,price,stress)
                item[f'{side}_{tag}_hurdle']=h
                passed = h is not None and 0.10 > h
                item[f'{side}_{tag}_passes']=passed
                previous = row[f'{side}_screen' if tag == 'base' else f'{side}_stress']
                assert passed == previous, (side,tag,passed,previous)
                if h is not None:
                    a=price+stress
                    cost=a+0.07*a*(1-a)
                    assert math.isclose(expit(logit(base)+h),cost,abs_tol=1e-12)
                    assert expit(logit(base)+h+1e-6)>cost
                    assert expit(logit(base)+h-1e-6)<cost
        out.append(item)
    print(json.dumps({'selection_count':len(out),'hypotheses_tested':0,'rows':out},indent=2))

if __name__ == '__main__': main()
