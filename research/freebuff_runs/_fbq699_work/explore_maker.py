import importlib.util, time, json, sys
import numpy as np, pandas as pd, duckdb
t0=time.time()
HERE='/workspace/master-betting/research/freebuff_runs'
spec=importlib.util.spec_from_file_location('mfs', HERE+'/maker_fill_simulator.py')
mfs=importlib.util.module_from_spec(spec); spec.loader.exec_module(mfs)
# shadow sim
sh=mfs.standardize_shadow_cache(HERE+'/fbq404_work/shadow_sim.parquet')
print('shadow rows',len(sh),'dates',sh.slate_date.nunique())
# time buckets available in shadow_sim: minutes_to_tip ~17? single horizon likely
print('shadow mtt', sh.minutes_to_tip.describe().to_dict())
print('shadow series', sh.series.value_counts().to_dict())
print('shadow spread', sh.spread.value_counts().head(8).to_dict())
for scope, sub0 in [('ALL', sh), ('NBA', sh[sh.sport=='NBA']), ('NCAAB', sh[sh.sport=='NCAAB']), ('NHL', sh[sh.sport=='NHL'])]:
    for sb_name, lo, hi in [('1c',0,0.011),('2c',0.011,0.021),('3-5c',0.021,0.0501)]:
        sub=sub0[(sub0.spread>=lo-1e-9)&(sub0.spread<=hi+1e-9)]
        if len(sub)<30: continue
        for tag,lc,fc in [('bid','L_bid','fill_bid'),('bid1c','L_1c','fill_1c')]:
            st=mfs.cell_stats(sub, lc, fc, B=200, seed=699, include_date=True)
            if not st: continue
            pt=st['point']; cg=st['ci_gid']; cd=st['ci_date']
            print(f"SHADOW {scope} {sb_name} {tag} n={pt['n']} nf={pt['n_fill']} fill={pt['fill_rate']:.3f} y_all={pt['y_all']:.3f} y_fill={pt['y_fill']} adv={pt['adverse_vs_all']} adv_ci={cg.get('adverse_vs_all')} roi={pt['roi_fill_ceil']} roi_ci={cg.get('roi_fill_ceil')}")
print('elapsed shadow',time.time()-t0)
