
import pandas as pd,numpy as np
O="/workspace/master-betting/research/matchup_features/cos095b_impact"
g=pd.read_parquet(O+"/cache/games.parquet")
g=g[g.is_pretip==0].copy()
g["margin"]=g.hs-g.aws
for s,d in g.groupby("season"):
 print(s,len(d),"corr spread",round(d.spread_home.corr(d.margin),3),"corr ml",round(d.p_home.corr(d.margin),3),
 "resid sd",round((d.margin+d.spread_home).std(),3),"home win",round((d.margin>0).mean(),3))
import pyarrow.parquet as pq
p="/tmp/mr_overnight_20261226/qtl_graded_near_tip.parquet"
cols=["snapshot_ts_utc","sport","series","game_key","ticker","game_id","game_start_utc","minutes_to_tip","pregame","bid","ask","ask_valid","mid","player","team","proj_minutes","side","line","y","outcome_state"]
d=pd.read_parquet(p,columns=cols,filters=[("sport","==","NBA")])
d.to_parquet(O+"/cache/f3_kalshi_panel.parquet",index=False)
print(len(d),d.pregame.value_counts(dropna=False).to_dict(),d.y.value_counts(dropna=False).to_dict())
print("duplicates",d.duplicated(["ticker","side"]).sum())
b=pd.read_parquet("/workspace/master-betting/research/freebuff_runs/fs_nba_base.parquet",columns=["gid","pid","date_et","season","market","line","nv_over","over","actual","min_mean"])
print(b.groupby("season").size())
print(b.market.value_counts())
print("pushes",(b.actual==b.line).sum(),"null",b.isna().sum().to_dict())
f=pd.read_parquet("/workspace/master-betting/research/freebuff_runs/fbq015_legs.parquet",columns=["sport","season","market","side","ask","fair","hit"],filters=[("sport","==","NBA")])
print(f.groupby(["season","market"],dropna=False).size().to_string())
print(f.side.value_counts().to_dict(),"equal ask fair",(f.ask==f.fair).mean())
