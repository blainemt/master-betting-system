
import os, json, gc, glob
import pandas as pd
import pyarrow.parquet as pq
B="/workspace/master-betting"
for p in ["research/matchup_features/phase5_player_perf/cache/f1_player_game.parquet","research/matchup_features/phase5_player_perf/cache/f1_team_game.parquet","research/matchup_features/phase5_player_perf/cache/f23_player_game.parquet","research/matchup_features/phase5_player_perf/cache/game_lines.parquet"]:
 f=pq.ParquetFile(f"{B}/{p}")
 print("=== ",p,f.metadata.num_rows, f.schema_arrow.names)
for p in ["data/nba_factors/team_games.pkl","data/nba_factors/pbp_team.pkl"]:
 d=pd.read_pickle(f"{B}/{p}")
 print("===",p,type(d))
 if isinstance(d,pd.DataFrame):
  print(d.shape, list(d.columns))
  print(d.head(2).to_string()[:2500])
 else: print(str(d)[:1000])
 del d; gc.collect()

def short(v, depth=0):
 if isinstance(v,dict):
  if depth>=3: return {k:type(x).__name__ for k,x in list(v.items())[:20]}
  return {k:short(x,depth+1) for k,x in list(v.items())[:30]}
 if isinstance(v,list):
  return [len(v)] + ([short(v[0],depth+1)] if v else [])
 return v

for p in ["data/nba_factors/summary_slim/401839023.json","data/raw/nba_v2/updates/2026-12-26/2026-12-25.json"]:
 with open(f"{B}/{p}") as f: d=json.load(f)
 print("===",p,json.dumps(short(d))[:3500])
