
import pandas as pd, numpy as np, json, collections
p="/tmp/mr_overnight_20261226/qtl_graded_near_tip.parquet"
d=pd.read_parquet(p)
print(d.shape,list(d.columns))
d=d[d.sport.astype(str).str.upper()=="NBA"]
print("nba",len(d))
print(d.iloc[0].to_dict())
for c in ["series","side","market_type"]:
 if c in d: print(c,d[c].value_counts(dropna=False).head(25).to_dict())
for c in d.columns:
 if "date" in c or c in ("tip_pt","day"):
  print(c,d[c].astype(str).min(),d[c].astype(str).max(),d[c].nunique())
print("proj",d.proj_minutes.describe().to_dict())
print(d[d.series.astype(str).str.contains("SPREAD")].head(2).T.to_string()[:3000])
