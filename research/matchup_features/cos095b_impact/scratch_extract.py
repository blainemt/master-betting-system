
import os, gc, json, resource
import pandas as pd
import numpy as np
B="/workspace/master-betting"
O=B+"/research/matchup_features/cos095b_impact"
os.makedirs(O+"/cache",exist_ok=True)
pf=pd.read_pickle(B+"/data/nba_factors/player_features.pkl")
print(pf.shape)
print(list(pf.columns))
want=["gid","pid","team","opp","date","season","posg","player_name","name","starter","min","pts","reb","ast","oreb","dreb","blk","stl","tov","pf","fgm","fga","tpm","tpa","ftm","fta","pm","plus_minus","margin"]
cols=[c for c in want if c in pf.columns]
d=pf.loc[pf.season.isin([2023,2024,2025]),cols].copy()
del pf; gc.collect()
d["gid"]=d.gid.astype(str); d["pid"]=d.pid.astype(str)
d.to_parquet(O+"/cache/hist_players.parquet",index=False)
print(d.head(3).to_string())
print(d.groupby("season").size())
print("dates",d.date.min(),d.date.max())
print("nulls",d.isna().sum().to_dict())
print("maxrss MB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
