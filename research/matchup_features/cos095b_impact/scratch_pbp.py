
import os, json, glob, collections
import pyarrow.parquet as pq
B="/workspace/master-betting"
O=B+"/research/matchup_features/cos095b_impact/cache"
p=O+"/play_by_play_2024.parquet"
if os.path.exists(p):
 f=pq.ParquetFile(p)
 print(f.metadata.num_rows, f.metadata.num_row_groups)
 print(f.schema_arrow)
 t=next(f.iter_batches(batch_size=8)).to_pylist()
 for r in t: print(r)

with open(B+"/data/nba_factors/summary_slim/401839023.json") as f: d=json.load(f)
c=collections.Counter(p["t"] for p in d["plays"])
print(c)
seen=set()
for p in d["plays"]:
 t=p["t"]
 if t not in seen:
  seen.add(t); print(p)
