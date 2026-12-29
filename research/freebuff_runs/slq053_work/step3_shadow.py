#!/usr/bin/env python3
"""SLQ-053 Step 3: sanctioned maker_fill_simulator on shadow_sim.parquet."""
import importlib.util, json
from pathlib import Path
import numpy as np, pandas as pd

HERE=Path('/workspace/master-betting/research/freebuff_runs')
spec=importlib.util.spec_from_file_location('ms',HERE/'maker_fill_simulator.py')
ms=importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
s=ms.standardize_shadow_cache(HERE/'fbq404_work/shadow_sim.parquet')
print('shadow rows',len(s),'dates',s.slate_date.nunique(),'min date',s.slate_date.min(),'max',s.slate_date.max())
s['is_tight']=(s.spread<=0.0200001).astype(int)
s['is_wide']=(s.spread>=0.03-1e-9).astype(int)
s['is_late']=((s.minutes_to_tip>0)&(s.minutes_to_tip<=45)).astype(int)
s['band']=pd.cut(s.L,[0.15,0.40,0.70,0.90],labels=['15-40','40-70','70-90']).astype(str)

out={}
cells={
 'all_bid': (s, 'L_bid','fill_bid'),
 'all_bid1c': (s,'L_1c','fill_1c'),
 'late_bid': (s[s.is_late==1],'L_bid','fill_bid'),
 'late_bid1c': (s[s.is_late==1],'L_1c','fill_1c'),
 'late_tight_le2c_bid': (s[(s.is_late==1)&(s.is_tight==1)],'L_bid','fill_bid'),
 'late_tight_le2c_bid1c': (s[(s.is_late==1)&(s.is_tight==1)],'L_1c','fill_1c'),
 'late_wide_gt3c_bid': (s[(s.is_late==1)&(s.is_wide==1)],'L_bid','fill_bid'),
 'late_40_70_tight_bid': (s[(s.is_late==1)&(s.is_tight==1)&(s.band=='40-70')],'L_bid','fill_bid'),
}
for k,(z,lc,fc) in cells.items():
    st=ms.cell_stats(z,lc,fc,B=1000,seed=53000+len(out))
    p=st['point']
    out[k]=dict(n=p['n'],n_fill=p['n_fill'],fill_rate=p['fill_rate'],y_all=p['y_all'],y_fill=p['y_fill'],
                adverse_vs_all=p['adverse_vs_all'],adverse_vs_unfilled=p['adverse_vs_unfilled'],
                roi_fill_ceil=p['roi_fill_ceil'],roi_fill_ceil_07=p['roi_fill_ceil_07'],roi_uncond_ceil=p['roi_uncond_ceil'],
                ci_gid_adverse=st['ci_gid']['adverse_vs_all'],ci_date_adverse=st['ci_date']['adverse_vs_all'],
                ci_gid_roi=st['ci_gid']['roi_fill_ceil'],ci_date_roi=st['ci_date']['roi_fill_ceil'],
                n_games=p['n_games'],n_dates=p['n_dates'],
                TOO_SHORT=bool(p['n_dates']<14))
    print(k,json.dumps(out[k]))
print('\nminutes_to_tip quantiles:',np.percentile(s.minutes_to_tip,[0,5,25,50,75,95,100]).round(2))
print('spread cents:',s.spread.round(2).value_counts().sort_index().to_dict())
(HERE/'slq053_work/shadow_audit.json').write_text(json.dumps(out,indent=2))
