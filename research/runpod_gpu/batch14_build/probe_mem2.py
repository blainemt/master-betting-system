import sys
sys.argv=['x']; sys.path.insert(0,'.')
import run_gpu_batch14 as b, gc
dd='data'
od=b.b9.load_odds(dd); print('odds', b.b9.rss(), od.memory_usage(deep=True).sum()/1e6, flush=True)
print(od.dtypes.to_dict())
idx=b.b9.OddsIndex(od); print('idx', b.b9.rss(), flush=True)
idx.overround = b.b9.estimate_overrounds(od); print('ovr', b.b9.rss(), flush=True)
G=b.game_lines(od); print('lines', b.b9.rss(), len(G), flush=True)
