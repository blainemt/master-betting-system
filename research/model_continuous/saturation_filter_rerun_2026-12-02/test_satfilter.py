#!/usr/bin/env python3
"""Checks for the saturation-filter switch. Run: python3 test_satfilter.py  (read-only)"""
import sys, pandas as pd, numpy as np
sys.path.insert(0,'/workspace/master-betting/research/large_parlay_joint_2026-12-01')
import lpj
old=lambda d: ~((d.model_p>.001)&(d.model_p<.999))
f=pd.read_parquet('/workspace/scratch/large_parlay_joint/k_legs_frozen.parquet')   # Dec 1, pre-clamp, no model_p_raw
n=pd.read_parquet('/workspace/master-betting/research/mass_search/data/k_legs.parquet')   # 7:08 AM Dec 2, clamped, has model_p_raw
assert 'model_p_raw' not in f.columns and 'model_p_raw' in n.columns
assert (lpj.saturated_mask(f)==old(f)).all(), 'frozen table: new mask must equal old rule'
assert old(f).sum()==448 and old(n).sum()==0, 'old value rule is blind on the clamped table'
m=lpj.saturated_mask(n); assert m.sum()==448, m.sum()
assert set(n.ticker[m]+n.side[m])==set(f.ticker[old(f)]+f.side[old(f)]) , 'same 448 legs'
raw=n.model_p_raw.astype(float); assert not (m & (raw>.001)&(raw<.999)).any()
assert ((n.model_p_capped)&~m).sum()==308   # legit-but-clamped 0.99-0.999 / 0.001-0.01 rows: NOT saturated under the old rule, kept
d=n[n.direction.isin(['More','Less'])].drop_duplicates('ticker').copy(); d['sat']=lpj.saturated_mask(d); p2=np.where(~d.sat,d.model_p,d.ask)
assert np.allclose(p2[d.sat.values],d.ask[d.sat].values), 'p2 must equal ask on saturated legs'
print('ALL OK: frozen parity 448/448, 7:08 file 448 caught (old rule 0), 308 clamped-but-legit rows retained, p2==ask on saturated')
