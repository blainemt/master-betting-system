"""CLA-144: compact print of the final result files for the report."""
import pandas as pd

O = "/workspace/master-betting/research/claude_architect/reports/CLA-144_scripts/"
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 400)
pd.set_option("display.max_columns", 40)

print(open(O + "shot_types.csv").read())
M = pd.read_csv(O + "eval_box_models.csv")
print(M[M.arm.isin(["baseline", "share", "eff", "type_only", "depend", "opp", "volume", "all", "ctrl"])][
    ["rg", "slice", "arm", "n", "dates", "leg_hit", "leg_expected", "brier", "logloss", "d_brier", "se", "z"]].to_string(index=False))
C = pd.read_csv(O + "eval_box_controls.csv")
print(C[C.season == "both"].to_string(index=False))
B = pd.read_csv(O + "eval_box_buckets.csv")
print(B[(B.season == "both") & (B.feature.isin(["sca_sh", "sc_efg"])) & (B.tercile != "high-low")][
    ["leg_set", "feature", "tercile", "n", "feat_mean", "expected", "hit", "hit_minus_exp", "se", "z", "brier"]].to_string(index=False))
H = B[B.tercile == "high-low"]
print(H.pivot_table(index=["leg_set", "feature"], columns="season", values="hit_minus_exp").round(4).to_string())
print("high-low tests total", len(H), "abs z>=2", int((H.z.abs() >= 2).sum()))
Hb = H[H.season == "both"]
print("season=both tests", len(Hb), "abs z>=2", int((Hb.z.abs() >= 2).sum()))
V = pd.read_csv(O + "eval_box_buckets_vs_ctrl.csv")
print(V.to_string(index=False))
print(pd.read_csv(O + "eval_box_feeder.csv").to_string(index=False))
K = pd.read_csv(O + "eval_box_coefs.csv")
print(K[K.group.isin(["sca_only", "uas_only", "eff", "ctrl+share"])].pivot_table(index=["rg", "group", "feat"], columns="fold", values="std_coef").round(3).to_string())
OOF = pd.read_csv(O + "eval_box_oof.csv", usecols=["rg", "fold", "sd", "y", "p0", "se"])
print(OOF.groupby(["rg", "fold"]).agg(n=("y", "size"), dates=("sd", "nunique"), first=("sd", "min"), last=("sd", "max")).to_string())
T = pd.read_csv(O + "eval_tail.csv")
print("tail tests", len(T), "abs z>=2", int((T.z.abs() >= 2).sum()), "abs slope z>=2", int((T.slope_z.abs() >= 2).sum()))
W = pd.read_csv(O + "eval_legs_wf.csv")
print("wf tests", len(W), "improve", int((W.z <= -2).sum()), "worsen", int((W.z >= 2).sum()))
print(W[(W.market == "player_points")].to_string(index=False))
