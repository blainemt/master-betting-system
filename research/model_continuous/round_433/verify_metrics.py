#!/usr/bin/env python3
"""Independently recompute paired point scores and game bootstrap from accepted rows."""
import json, math, random
from pathlib import Path
import numpy as np
out=Path(__file__).resolve().parent
for filename, records in [('increment.json', json.loads((out/'verified_delta.json').read_text())['scores']), ('cumulative.json',json.loads((out/'cumulative.json').read_text())['scores'])]:
    saved=json.loads((out/filename).read_text()); saved=saved.get('overall',saved)
    assert len(records)==len({r['game_id'] for r in records})==saved['n']
    b=[];l=[]
    for r in records:
        p,a,y=r['model_p'],r['ask'],r['y']; b.append((p-y)**2-(a-y)**2)
        l.append(math.log(a/p) if y else math.log((1-a)/(1-p)))
    mean=lambda xs:sum(xs)/len(xs)
    assert saved['hits']==sum(r['y'] for r in records)
    assert math.isclose(saved['model_minus_ask_brier'],mean(b),abs_tol=1e-12)
    assert math.isclose(saved['model_minus_ask_log_loss'],mean(l),abs_tol=1e-12)
    if len(records) < 10:
        print(filename, 'verified', len(records), 'paired row(s); no interval')
        continue
    rng=random.Random(20261201); sb=[];sl=[]
    for _ in range(2000):
        idx=[rng.randrange(len(records)) for _ in records]
        sb.append(mean([b[i] for i in idx]));sl.append(mean([l[i] for i in idx]))
    for key, values in [('brier_ci',sb),('log_loss_ci',sl)]:
        assert np.allclose(saved[key],np.percentile(values,[2.5,97.5]),atol=1e-12,rtol=0)
    print(filename, 'verified',len(records),'paired rows and game bootstrap intervals')
