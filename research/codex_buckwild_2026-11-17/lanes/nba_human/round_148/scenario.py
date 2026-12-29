#!/usr/bin/env python3
"""Offline logical sensitivity of pregame cohort; never accesses target outcomes."""
import hashlib, itertools, json, math
from pathlib import Path

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parent / 'round_140' / 'cohort.json'

def fee(p):
    return .07*p*(1-p)

def roi(ys, prices):
    if not prices:
        return None
    cost = sum(p+fee(p) for p in prices)
    return (sum(ys)-cost)/cost

def ll(p,y):
    return -(y*math.log(p)+(1-y)*math.log1p(-p))

def mean(values):
    return sum(values)/len(values)

def evaluate(rows, bits, sign):
    y = list(bits)
    p = [r['forecast_'+sign] for r in rows]
    ask = [r['market']['yes_ask'] for r in rows]
    midpoint = [r['midpoint'] for r in rows]
    losses = {name: {'ll': mean([ll(q,v) for q,v in zip(pr,y)]),
                     'brier': mean([(q-v)**2 for q,v in zip(pr,y)]),
                     'calibration': mean([v-q for q,v in zip(pr,y)])}
              for name,pr in [('model',p),('ask',ask),('mid',midpoint)]}
    passes = all(losses['model'][k] < losses[b][k]-1e-12
                 for k in ('ll','brier') for b in ('ask','mid'))
    side = 'YES' if sign == 'plus' else 'NO'
    side_y = y if side == 'YES' else [1-v for v in y]
    prices = [r['market'][side.lower()+'_ask'] for r in rows]
    stressed = [(v,q+.01) for v,q in zip(side_y,prices) if q+.01 < 1]
    stress_roi = roi([v for v,q in stressed], [q for v,q in stressed])
    return {'model_beats_both':passes, 'side':side,
            'roi':roi(side_y,prices), 'stress_roi':stress_roi,
            'stress_excluded':len(y)-len(stressed),
            'll_gain_ask':losses['ask']['ll']-losses['model']['ll'],
            'brier_gain_ask':losses['ask']['brier']-losses['model']['brier'],
            'losses':losses}

def verify():
    assert abs(fee(.5)-.0175)<1e-12
    assert abs(roi([1],[.5]) - (.4825/.5175)) < 1e-12
    assert abs(roi([0],[.5]) + 1) < 1e-12
    assert abs(ll(.5,1)-math.log(2))<1e-12
    assert abs(ll(.2,0)-ll(.8,1))<1e-12
    assert len(set(itertools.product((0,1),repeat=5)))==32
    for y in (0,1):
        assert y+(1-y)==1
    return '6 arithmetic and enumeration assertions passed'

def main():
    verification = verify()
    raw=SOURCE.read_bytes()
    rows=json.loads(raw)['rows']
    assert len(rows)==5 and len({r['game_id'] for r in rows})==5
    assignments=list(itertools.product((0,1),repeat=5))
    output={'source_sha256':hashlib.sha256(raw).hexdigest(), 'frozen_games':5,
            'global_assignments':len(assignments), 'verification':verification,
            'interpretation':'hypothetical states; no target outcomes read', 'factors':{}}
    for factor in 'ABC':
        indices=[i for i,r in enumerate(rows) if r['flags'][factor]]
        selected=[rows[i] for i in indices]
        if not selected:
            output['factors'][factor]={'games':0,'distinct_assignments':0,'directions':{}}
            continue
        vectors=sorted({tuple(a[i] for i in indices) for a in assignments})
        d={'games':len(selected),'distinct_assignments':len(vectors),'directions':{}}
        for sign in ('minus','plus'):
            evaluations=[evaluate(selected,bits,sign) for bits in vectors]
            def span(key):
                vals=[v[key] for v in evaluations if v[key] is not None]
                return [min(vals),max(vals)] if vals else None
            d['directions'][sign]={'side':evaluations[0]['side'],
               'model_beats_ask_and_mid_both_metrics':sum(e['model_beats_both'] for e in evaluations),
               'positive_stress_roi':sum(e['stress_roi'] is not None and e['stress_roi']>1e-12 for e in evaluations),
               'both_conditions':sum(e['model_beats_both'] and e['stress_roi'] is not None and e['stress_roi']>1e-12 for e in evaluations),
               'roi_range':span('roi'),'stress_roi_range':span('stress_roi'),
               'll_gain_ask_range':span('ll_gain_ask'),'brier_gain_ask_range':span('brier_gain_ask'),
               'max_stress_excluded':max(e['stress_excluded'] for e in evaluations)}
        output['factors'][factor]=d
    (BASE/'scenario_results.json').write_text(json.dumps(output,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps(output,indent=2,sort_keys=True,allow_nan=False))

if __name__=='__main__':
    main()
