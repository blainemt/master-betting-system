
import pandas as pd, pyarrow.parquet as pq, json, collections, os
B="/workspace/master-betting"
for p in ["research/freebuff_runs/fs_nba_base.parquet","research/freebuff_runs/fbq015_legs.parquet"]:
 f=pq.ParquetFile(B+"/"+p)
 print("===",p,f.metadata.num_rows,f.schema_arrow.names)
 d=next(f.iter_batches(batch_size=3)).to_pandas()
 print(d.to_string()[:2500])

cnt=collections.Counter(); sample=None; spread=None
with open(B+"/data/real_kalshi_combos.jsonl") as f:
 for line in f:
  r=json.loads(line)
  for lg in r.get("legs") or []:
   if not isinstance(lg,dict): continue
   tk=str(lg.get("market_ticker") or lg.get("ticker") or "")
   if tk.startswith("KXNBA"):
    cnt[(tk.split("-")[0],str(lg.get("outcome")))]+=1
    if sample is None and lg.get("outcome") in ("hit","miss") and lg.get("side_ask") is not None and "SPREAD" not in tk and "GAME" not in tk:
      sample=({k:v for k,v in r.items() if k!="legs"},lg)
    if spread is None and "KXNBASPREAD" in tk and lg.get("outcome") in ("hit","miss"):
      spread=lg
print(cnt.most_common(40))
print("SAMPLE",json.dumps(sample)[:5000])
print("SPREAD",json.dumps(spread)[:3000])
