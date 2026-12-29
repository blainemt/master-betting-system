
import pandas as pd, numpy as np
O="/workspace/master-betting/research/matchup_features/cos095b_impact"
g=pd.read_parquet(O+"/cache/games.parquet")
print(g[g.date>="2026-12-23"][["gid","date","home","away","hs","aws","is_pretip"]].to_string(index=False))
p=pd.read_parquet(O+"/nba_impact_priors.parquet")
c=[x for x in p if x.startswith("imp_nba_")]
print(p[c].describe().T[["mean","std","min","50%","max"]].round(3).to_string())
d=p[p.slate_date=="2026-12-26"].sort_values("imp_nba_bpm_ewm",ascending=False)
print(d[["player_name","team","last_prior_date","imp_nba_bpm_ewm","imp_nba_min_ewm","imp_nba_ng_on_off_shrunk"]].head(10).to_string(index=False))
print("last dates",p[p.slate_date=="2026-12-25"].last_prior_date.max())
