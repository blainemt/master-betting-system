import sys
sys.argv=['x']; sys.path.insert(0,'.')
import run_gpu_batch14 as b, gc
print('import', b.b9.rss(), flush=True)
T,a=b.load_graded('data'); print('graded', b.b9.rss(), flush=True)
w,si=b.load_snapshot_paths('data'); print('snaps', b.b9.rss(), w.memory_usage(deep=True).sum()/1e6, flush=True)
