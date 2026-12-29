import sys
sys.argv=['x']; sys.path.insert(0,'.')
import run_gpu_batch14 as b, gc
dd='data'
od=b.b9.load_odds(dd)
for c in ['sport','kind','snapshot_ts','commence_time','event_id','home_team','away_team','bookmaker','market','outcome','player','sport_u','home_c','away_c']:
    od[c]=od[c].astype('category')
gc.collect(); print('odds cat', b.b9.rss(), od.memory_usage(deep=True).sum()/1e6, flush=True)
idx=b.b9.OddsIndex(od); print('idx', b.b9.rss(), flush=True)
idx.overround = b.b9.estimate_overrounds(od); print('ovr', b.b9.rss(), flush=True)
G=b.game_lines(od); print('lines', b.b9.rss(), len(G), flush=True)
print(G.head(5).to_string()); print(G.home_spread.describe(), G.game_total.describe())
