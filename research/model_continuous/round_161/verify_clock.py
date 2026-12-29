#!/usr/bin/env python3
"""Reconstruct the groups and bootstrap with independent array calculations."""
import csv
import gzip
import json
import random
from collections import Counter
from pathlib import Path
import numpy as np

root = Path('research/model_continuous')
def read(path):
    with gzip.open(root/path, 'rt', newline='') as f:
        return list(csv.DictReader(f))
def key(r):
    return (r['gid'], r['pid'], r['market'])
trans = read('round_157/structured_rows.csv.gz')
restored = {key(r) for r in trans if r['after_excluded'] == '0' and r['before_excluded'] == '1'}
old = {key(r) for r in trans if r['after_excluded'] == '0' and r['before_excluded'] == '0'}
assert not (restored & old)
rows = read('round_158/corrected_rows.csv.gz')
assert {key(r) for r in rows} == restored | old
games = sorted({r['gid'] for r in rows})
lookup = {g:i for i,g in enumerate(games)}
group_idx = np.array([0 if key(r) in restored else 1 for r in rows])
game_idx = np.array([lookup[r['gid']] for r in rows])
p = np.array([float(r['p_clock']) for r in rows]); q = np.array([float(r['p_ignore']) for r in rows]); y = np.array([int(r['y']) for r in rows])
pc = np.clip(p, .001, .999); qc = np.clip(q, .001, .999)
b = (p-y)**2-(q-y)**2
l = -(y*np.log(pc)+(1-y)*np.log1p(-pc))+(y*np.log(qc)+(1-y)*np.log1p(-qc))
mat = np.zeros((2,len(games),3))
for i in range(2):
    mask = group_idx==i
    mat[i,:,0] = np.bincount(game_idx[mask], minlength=len(games))
    mat[i,:,1] = np.bincount(game_idx[mask], weights=b[mask], minlength=len(games))
    mat[i,:,2] = np.bincount(game_idx[mask], weights=l[mask], minlength=len(games))
result = json.loads((root/'round_161/clock_uncertainty.json').read_text())
point_sums=mat.sum(axis=1)
point=point_sums[:,1:]/point_sums[:,0,None]
rng=random.Random(161)
boot=[]
for _ in range(10000):
    chosen=Counter(rng.choice(games) for _ in games)
    weights=np.array([chosen[g] for g in games])
    sums=(mat*weights[None,:,None]).sum(axis=1)
    if np.any(sums[:,0]==0):
        continue
    boot.append(sums[:,1:]/sums[:,0,None])
boot=np.array(boot)
assert len(boot)==10000-result['omitted_zero_group_draws']
for idx, name in enumerate(('restored','previously_included')):
    assert int(point_sums[idx,0]) == result['groups'][name]['snapshots']
    assert int(np.count_nonzero(mat[idx,:,0])) == result['groups'][name]['games']
    assert len(restored if idx==0 else old)==result['groups'][name]['records']
    for j, metric in enumerate(('brier','log_loss')):
        out=result['groups'][name][metric]
        assert abs(out['estimate']-point[idx,j])<1e-12
        assert np.allclose(out['ci95'],np.quantile(boot[:,idx,j],[.025,.975]),atol=1e-12,rtol=0)
for j,metric in enumerate(('brier','log_loss')):
    out=result['groups']['restored_minus_previous'][metric]
    assert abs(out['estimate']-(point[0,j]-point[1,j]))<1e-12
    assert np.allclose(out['ci95'],np.quantile(boot[:,0,j]-boot[:,1,j],[.025,.975]),atol=1e-12,rtol=0)
out={'verified':True,'independent_method':'Vectorized losses, per-game bincount aggregation, multinomial game weights and numpy percentile interpolation; compared all estimates and intervals to 1e-12.', 'snapshots':len(rows),'games':len(games),'replicates':len(boot),'restored_records':len(restored),'previous_records':len(old)}
(root/'round_161/clock_verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
