import sys, os, gc
sys.argv=['x']
sys.path.insert(0,'.')
import run_gpu_batch14 as b
import pandas as pd
dd='data'
T,a=b.load_graded(dd); print('graded', b.b9.rss(), flush=True)
w,si=b.load_snapshot_paths(dd); print('snaps', b.b9.rss(), len(w), w.dtypes.to_dict(), flush=True)
q,qi=b.load_prot_quotes(dd); print('prot', b.b9.rss(), flush=True)
T=b.attach_quotes(T,w,q); print('attach', b.b9.rss(), flush=True)
od=b.b9.load_odds(dd); print('odds', b.b9.rss(), len(od), flush=True)
idx=b.b9.OddsIndex(od); print('idx', b.b9.rss(), flush=True)
