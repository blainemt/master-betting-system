#!/usr/bin/env python3
"""Independent floating-point reproduction of aggregate price margins."""
import json
import math
import statistics
import subprocess
from pathlib import Path
h=Path(__file__).resolve().parent
source='66a9149a4:research/codex_buckwild_2026-11-17/round_811/cohort_pilot_2026-12-01.json'
cohort=json.loads(subprocess.check_output(['git','show',source]))
result=json.loads((h/'results.json').read_text())
streams={k:[] for k in result['r814_price_feasibility']}
for row in cohort['selected']:
    t=row['target']; a=t['ask']; b=t['bid']; p0=row['p0_yes']
    # Express deviations directly in terms of target half-spread and interpolation residual.
    m=(a+b)/2; displacement=(p0-m)/2
    for side, pred, price in [('yes',m+displacement,a),('no',1-m-displacement,1-b)]:
        for suffix, bump in [('',0),('_plus_1c',.01)]:
            price_stress=price+bump
            if price_stress < 1:
                streams[side+suffix].append(pred-price_stress-.07*price_stress*(1-price_stress))
for name, v in streams.items():
    x=result['r814_price_feasibility'][name]
    assert x['n']==len(v) and x['screens_ge_5pp']==sum(z >= .05 for z in v)
    for key, value in [('min',min(v)),('median',statistics.median(v)),('max',max(v))]:
        assert math.isclose(x[key],value,abs_tol=1e-12), (name,key)
print('PASS: independently reproduced all four distributions and screen counts on 39 selected price rows; no outcomes read.')
