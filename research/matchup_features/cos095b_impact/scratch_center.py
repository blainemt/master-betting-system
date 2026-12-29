
import sys
sys.path.insert(0,"/workspace/master-betting/research/matchup_features/cos095b_impact")
from build_nba_impact_priors import *
p=pd.read_parquet(CACHE+"/players.parquet")
p=p[(p.season==2023)&(p.is_pretip==0)]
o=(0.70*p.pts-0.72*p.fga-0.28*p.fta+0.55*p.ast+0.40*p.oreb-0.80*p.tov+0.10*p.tpm)
d=0.85*p.stl+0.75*p.blk+0.20*p.dreb-0.22*p.pf
print("per48",48*o.sum()/p["min"].sum(),48*d.sum()/p["min"].sum())
print((p.groupby("pid").apply(lambda x: pd.Series({"min":x["min"].sum()}),include_groups=False)).shape)
