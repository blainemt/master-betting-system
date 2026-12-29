import numpy as np
import pandas as pd
import pickle
from pathlib import Path

OUT = Path("research/freebuff_runs/fbq792_work")
OUT.mkdir(parents=True, exist_ok=True)

# ---------- Load box scores ----------
with open("research/freebuff_runs/fbq491_work/box_all.pkl", "rb") as f:
    box = pickle.load(f)
box = box.reset_index(drop=True)
box["date_et"] = pd.to_datetime(box["date_et"])
for c in ["reb", "fga", "fgm", "tpa", "tpm", "min"]:
    box[c] = pd.to_numeric(box[c], errors="coerce")

# ---------- Team-game stats ----------
tg = (
    box.groupby(["gid", "date_et", "team"], as_index=False)
    .agg(team_fga=("fga", "sum"), team_fgm=("fgm", "sum"), team_tpa=("tpa", "sum"), team_reb=("reb", "sum"))
)
tg["team_exp_misses"] = tg["team_fga"] - tg["team_fgm"] - 0.5 * tg["team_tpa"]  # FGA*(1-eFG%)
tg["team_long3"] = tg["team_tpa"] / tg["team_fga"]

# opponent perspective: each team row meets the other team in the same gid
opp = tg.rename(columns={"team": "opp", "team_fga": "opp_fga", "team_fgm": "opp_fgm", "team_tpa": "opp_tpa",
                         "team_reb": "opp_reb", "team_exp_misses": "opp_exp_misses", "team_long3": "opp_long3"})
tp = tg.merge(opp, on=["gid", "date_et"], suffixes=("", "_opp"))
tp = tp[tp["team"] != tp["opp"]]
tp = tp[["gid", "date_et", "team", "opp", "team_exp_misses", "team_long3", "team_reb",
         "opp_exp_misses", "opp_long3", "opp_reb"]]

# Team rebound-chance concentration (HHI of player rebound share) per gid-team
sh = box.copy()
sh["team_reb_g"] = sh.groupby(["gid", "team"])["reb"].transform("sum")
sh["share"] = sh["reb"] / sh["team_reb_g"]
hhi = sh.groupby(["gid", "date_et", "team"]).apply(lambda g: float((g["share"] ** 2).sum()), include_groups=False)
hhi = hhi.reset_index(name="team_reb_hhi")
tp = tp.merge(hhi, on=["gid", "date_et", "team"], how="left")

# Per-team date grid of cumulative PRIOR (shifted expanding) averages
td = tp[["date_et", "team", "team_exp_misses", "team_long3", "team_reb_hhi"]].copy()
td = td.sort_values(["team", "date_et"])
def prior_avgs(g):
    g = g.sort_values("date_et")
    return pd.DataFrame({
        "pri_team_exp_misses": g["team_exp_misses"].shift(1).expanding().mean(),
        "pri_team_long3": g["team_long3"].shift(1).expanding().mean(),
        "pri_team_reb_hhi": g["team_reb_hhi"].shift(1).expanding().mean(),
    }, index=g.index)
tdp = td.groupby("team", group_keys=False).apply(prior_avgs)
td = pd.concat([td.reset_index(drop=True), tdp.reset_index(drop=True)], axis=1)
# latest row per (team, date) = that game's prior values
team_date_prior = td.sort_values("date_et").groupby(["date_et", "team"], as_index=False).tail(1)

# ---------- Teammate-out from injury reports (only 2026-10-21..2026-11-30, i.e. 2026-27 season) ----------
try:
    inj = pd.read_parquet("research/ideas/data_dig/clean/nba_official_injury_reports_2026-10-21_2026-11-30.parquet")
    inj = inj.rename(columns={"game_date": "inj_game_date"})
    inj["inj_game_date"] = pd.to_datetime(inj["inj_game_date"], errors="coerce")
    inj["report_asof_et"] = pd.to_datetime(inj["report_asof_et"], errors="coerce", format="mixed")
    out_players = inj[inj["status"].astype(str).str.contains("Out", case=False, na=False)]
    # teammate out: any Out report for same team on/before game date
    out_players = out_players.dropna(subset=["inj_game_date"]).copy()
    out_players["team_norm"] = out_players["team"].astype(str).str.upper().str.strip()
    out_players["player_norm"] = out_players["player"].astype(str).str.lower().str.replace(r"\s+"," ",regex=True).str.strip()
except Exception as e:
    print("injury load failed:", e)
    out_players = pd.DataFrame(columns=["team_norm","player_norm","inj_game_date"])

# ---------- Load legs ----------
legs = pd.read_parquet("research/freebuff_runs/fs_parlay_legs.parquet")
nr = legs[(legs["sport"] == "NBA") & (legs["market"] == "reb") & (legs["price_source"] == "consensus_main")].copy()
nr["date"] = pd.to_datetime(nr["date"])
nr["name_norm"] = nr["entity"].astype(str).str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
print("NBA reb consensus_main legs:", len(nr))

# Player prior features from fs_nba_base (stat == reb), deduped one row per gid+player
b = pd.read_parquet("research/freebuff_runs/fs_nba_base.parquet")
rb = b[b["stat"] == "reb"].copy()
rb["date_et"] = pd.to_datetime(rb["date_et"])
rb["name_norm"] = rb["player"].astype(str).str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
rb = rb.sort_values("date_et").groupby(["gid", "name_norm"], as_index=False).tail(1)
rb_keep = ["gid", "name_norm", "team", "opp", "date_et", "mean_stat", "n_prior", "sd_stat",
           "dvp_posg_reb", "pace_game", "rest_days", "b2b", "actual", "reb", "min"]
rb = rb[[c for c in rb_keep if c in rb.columns]]
print("fs_nba_base reb rows:", len(rb))

m = nr.merge(rb, on=["gid", "name_norm"], how="left", suffixes=("", "_rb"))
print("joined to fs_nba_base:", len(m), "unmatched player:", m["mean_stat"].isna().sum())

# Map team/opp date prior features from box
def map_prior(df, team_col, date_col, prefix):
    d = df[[date_col, team_col]].dropna()
    d = d.merge(team_date_prior, left_on=[date_col, team_col], right_on=["date_et", "team"], how="left")
    return d[[c for c in d.columns if c.startswith("pri_")]].add_prefix(prefix + "_")

m = m.reset_index(drop=True)
for prefix, tc, dc in [("team", "team", "date_et"), ("opp", "opp", "date_et")]:
    part = map_prior(m, tc, dc, prefix)
    for c in part.columns:
        m[prefix + "_" + c.split("_", 1)[1]] = part[c].values

# Teammate out (2026-27 only): any Out injury report for same team with report date <= game date
if len(out_players):
    m["game_date_only"] = m["date_et"]
    m["teammate_out"] = 0
    m["teammate_out_unknown"] = 1
    for _, row in m.iterrows():
        if pd.isna(row["date_et"]):
            continue
        sub = out_players[(out_players["team_norm"] == str(row["team"]).upper()) &
                          (out_players["inj_game_date"] <= row["date_et"])]
        if len(sub):
            m.at[row.name, "teammate_out"] = 1
            m.at[row.name, "teammate_out_unknown"] = 0
else:
    m["teammate_out"] = 0
    m["teammate_out_unknown"] = 1

m["target_no"] = np.where(m["side"] == "NO", m["hit"].astype(int), np.nan)
m["p_market_side"] = np.where(m["side"] == "NO", m["fair"], 1.0 - m["fair"])
m["ask"] = pd.to_numeric(m["ask"], errors="coerce")
m["line"] = pd.to_numeric(m["line"], errors="coerce")
m["actual"] = pd.to_numeric(m["actual"], errors="coerce")
m["season"] = m["season"].astype(str)
m = m[(m["season"].isin(["2023-24", "2024-25", "2025-26"]))]
m = m[~m["date"].dt.strftime("%m-%d").isin(["11-28", "11-29"])]

feat_cols = ["mean_stat", "n_prior", "sd_stat", "dvp_posg_reb", "pace_game",
             "team_pri_team_exp_misses", "opp_pri_team_exp_misses", "opp_pri_team_long3",
             "team_pri_team_reb_hhi", "teammate_out", "teammate_out_unknown"]
for c in feat_cols:
    if c in m.columns:
        m[c] = pd.to_numeric(m[c], errors="coerce")
req = feat_cols + ["line", "ask", "fair", "side", "actual", "gid", "date", "season", "entity", "team"]
m = m.dropna(subset=req)
print("final analysis rows:", len(m), "by season:", m["season"].value_counts().to_dict())
print("NO legs:", (m["side"]=="NO").sum(), " YES legs:", (m["side"]=="YES").sum())
m.to_parquet(OUT / "analysis.parquet", index=False)
print("saved", OUT / "analysis.parquet")
print(m[["season","date","entity","team","opp","line","side","ask","fair","hit","mean_stat","n_prior",
         "team_pri_team_exp_misses","opp_pri_team_exp_misses","teammate_out"]].head(6).to_string())
