import importlib.util, time, json
import pandas as pd, numpy as np
from pathlib import Path

ROOT = Path('/workspace/master-betting')
spec = importlib.util.spec_from_file_location('fbq838', ROOT / 'research/freebuff_runs/fbq838_ml_mlb_k_residual_over_kalshi_mid_manager_leash.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
t = time.time()
f = m.build_starter_features()
print('built', f.shape, 'in', round(time.time()-t,1),'s')
f.to_parquet(ROOT / 'research/freebuff_runs/fbq854_work/features.parquet', index=False)
print('cols', list(f.columns))
