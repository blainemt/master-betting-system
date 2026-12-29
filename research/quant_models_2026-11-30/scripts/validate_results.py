import json
from pathlib import Path
import numpy as np
from score_priced import read, losses
p=Path('research/quant_models_2026-11-30/results')
r={name:json.loads((p/(name+'.json')).read_text()) for name in ['joint_copula','shrinkage','ensemble','minutes','kelly']}
d=read()
assert len(d)==59874 and d.game.nunique()==261
assert set(d.day).isdisjoint({'2026-11-28','2026-11-29'})
assert len(d[d.day<='2026-11-21'])==38708 and len(d[d.day>='2026-11-22'])==21166
assert (d.tts_h>0).all() and d.ask.max()==.90
x=d[d.day>='2026-11-22']; y=x.y.to_numpy()
for name in ('ask','prod','m','model_p'):
    actual=losses(x[name],y).mean(axis=0)
    expected=r['shrinkage']['baselines'][name]
    assert np.allclose(actual,[expected['logloss'],expected['brier']],atol=1e-14)
assert r['joint_copula']['barred_nov_28_29_excluded']
assert r['joint_copula']['dispersion']['pooled']['game']['n_legs']==3684
assert r['kelly']['eval']['n_tickets']==len([t for t in r['kelly']['tickets'] if t['part']=='eval'])
assert r['kelly']['eval']['timing_audit']['counts']['placement_at_or_after_start']==0
assert r['minutes']['eval_games']>=20
assert all(r['shrinkage'][name]['status']=='failed' for name in ['S1','S2','S3','S4'])
print('validated sample, baseline scores, locked window, coverage, and reported verdicts')
