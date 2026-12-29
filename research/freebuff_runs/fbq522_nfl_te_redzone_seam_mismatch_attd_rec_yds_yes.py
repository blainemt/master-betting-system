#!/usr/bin/env python3
"""FBQ-522: NFL Tight-End Red-Zone Target Share & Seam-Route Mismatch vs
Linebacker-Weak Defenses (ATTD + Rec-Yds YES).

Research only. Zero live wiring, zero betting/API/secrets, zero SQLite opened.
All inputs are existing derived parquet/csv/jsonl files. All new files are
inside research/freebuff_runs/. Exact Kalshi taker fee schedule. B=2000 cluster
bootstrap by game id (gid) and ET slate date. BH + Holm multiplicity control.
"""
import os, sys, re, json, time, glob, math, subprocess
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
RAW = os.path.join(ROOT, "research/nfl_specialist/ns9_cos028/raw")
CLEAN = os.path.join(ROOT, "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet")
OUT_JSON = os.path.join(HERE, "fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.json")
OUT_MD = os.path.join(HERE, "fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
TMP_PREDS = os.path.join(HERE, "_fbq522_tmp_oos_preds.parquet")
T0 = time.time()
LOG = []
def log(msg):
    m = f"[{time.time()-T0:6.1f}s] {msg}"
    print(m, flush=True); LOG.append(m)

# No-overwrite guard: target reports must not be git-tracked.
for target in (OUT_JSON, OUT_MD):
    if os.path.exists(target):
        r = subprocess.run(["git", "ls-files", "--error-unmatch", target],
                           cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {target} is git-tracked; stop.")

ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
def tns(s):
    return s.replace(ALIAS)
def as_num(x):
    return pd.to_numeric(x, errors="coerce")
def ceil_fee_1c(ask):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1.0 - a) * 100.0 - 1e-9) / 100.0
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))
def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))
def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))

# ---------------------------------------------------------------------------
# 1. Load games / weekly stats / PBP / participation and build causal features
# ---------------------------------------------------------------------------
gm = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"), low_memory=False,
                 usecols=["game_id", "season", "week", "game_type", "gameday",
                          "home_team", "away_team", "spread_line", "total_line"])
gm = gm[(gm["game_type"] == "REG") & gm["season"].between(2020, 2026)].copy()
gm["home_team"] = tns(gm["home_team"]); gm["away_team"] = tns(gm["away_team"])
gm["gameday"] = pd.to_datetime(gm["gameday"])
gm["spread_line"] = as_num(gm["spread_line"]); gm["total_line"] = as_num(gm["total_line"])
gm_u = gm.drop_duplicates("game_id").set_index("game_id")
log(f"games REG 2020-2026: {len(gm)}")

wcols = ["season", "week", "season_type", "game_id", "team", "opponent_team",
         "player_id", "position", "targets", "carries", "receptions",
         "receiving_yards", "receiving_tds", "rushing_yards", "rushing_tds",
         "attempts", "passing_yards"]
ws = []
for y in range(2020, 2027):
    p = os.path.join(ROOT, f"data/raw/nfl_week_{y}.csv")
    if os.path.exists(p):
        ws.append(pd.read_csv(p, low_memory=False, usecols=wcols))
w = pd.concat(ws, ignore_index=True)
w = w[w["season_type"] == "REG"].copy()
w["team"] = tns(w["team"]); w["opponent_team"] = tns(w["opponent_team"])
for c in wcols[8:]:
    w[c] = as_num(w[c]).fillna(0.0)
w["pos"] = w["position"].astype(str).str.upper()
w["is_te"] = (w["pos"] == "TE").astype(float)
w = w.merge(gm[["game_id", "gameday"]].drop_duplicates("game_id"), on="game_id", how="left")
w["te_tgt"] = w["targets"] * w["is_te"]
w["te_rec"] = w["receptions"] * w["is_te"]
w["te_yds"] = w["receiving_yards"] * w["is_te"]
w["te_rtd"] = w["receiving_tds"] * w["is_te"]
w["te_rushyds"] = w["rushing_yards"] * w["is_te"]
w["te_rutd"] = w["rushing_tds"] * w["is_te"]
tg = w.groupby(["season", "week", "game_id", "gameday", "team", "opponent_team"], as_index=False).agg(
    team_pa=("attempts", "sum"), team_py=("passing_yards", "sum"),
    te_tgt=("te_tgt", "sum"), te_rec=("te_rec", "sum"), te_yds=("te_yds", "sum"),
    te_rtd=("te_rtd", "sum"), te_rushyds=("te_rushyds", "sum"), te_rutd=("te_rutd", "sum"))
tg["te_td"] = tg["te_rtd"] + tg["te_rutd"]
tg = tg[tg["gameday"].notna()].sort_values(["gameday", "game_id", "team"]).reset_index(drop=True)
tg["cum_yds"] = tg["te_yds"].cumsum(); tg["cum_pa"] = tg["team_pa"].cumsum(); tg["cum_td"] = tg["te_td"].cumsum()
rate_yds = tg["cum_yds"].shift(1) / tg["cum_pa"].shift(1).replace(0, np.nan)
rate_td = tg["cum_td"].shift(1) / tg["cum_pa"].shift(1).replace(0, np.nan)
dg = tg[["season", "week", "game_id", "gameday", "opponent_team", "team_pa", "te_yds", "te_td", "te_tgt"]].copy()
dg = dg.rename(columns={"opponent_team": "def_team", "team_pa": "off_pa",
                        "te_yds": "te_yds_allowed", "te_td": "te_td_allowed", "te_tgt": "te_tgt_allowed"})
dg["exp_yds"] = np.asarray(rate_yds) * tg["team_pa"].to_numpy(float)
dg["exp_td"] = np.asarray(rate_td) * tg["team_pa"].to_numpy(float)
dg["res_yds"] = dg["te_yds_allowed"] - dg["exp_yds"]
dg["res_td"] = dg["te_td_allowed"] - dg["exp_td"]
dg = dg.sort_values(["gameday", "game_id", "def_team"]).reset_index(drop=True)
for c, name in [("res_yds", "opp_te_yds_allowed_above_exp_prior"),
                ("res_td", "opp_te_td_allowed_above_exp_prior"),
                ("te_yds_allowed", "opp_te_yds_allowed_prior")]:
    dg[name] = dg.groupby("def_team")[c].transform(
        lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())
log(f"weekly team-games={len(tg)} defense rows={len(dg)}")

pidpos = w.groupby("player_id")["pos"].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else "")
pidpos = pidpos[pidpos.index.notna()].to_dict()

pbp_cols = ["game_id", "play_id", "posteam", "defteam", "yardline_100", "pass_location",
            "air_yards", "pass_attempt", "receiver_player_id", "complete_pass",
            "passing_yards", "touchdown"]
pfs = []
for y in range(2023, 2027):
    p = os.path.join(RAW, f"play_by_play_{y}.csv.gz")
    if os.path.exists(p):
        d = pd.read_csv(p, low_memory=False, usecols=pbp_cols)
        pfs.append(d)
pbp = pd.concat(pfs, ignore_index=True)
pbp["posteam"] = tns(pbp["posteam"]); pbp["defteam"] = tns(pbp["defteam"])
pbp = pbp[pbp["game_id"].isin(set(gm["game_id"]))].copy()
pbp["gameday"] = pbp["game_id"].map(gm_u["gameday"])
pbp["yardline_100"] = as_num(pbp["yardline_100"]); pbp["air_yards"] = as_num(pbp["air_yards"])
pbp["passing_yards"] = as_num(pbp["passing_yards"]).fillna(0.0)
pa = pbp[(pbp["pass_attempt"] == 1) & pbp["receiver_player_id"].notna()].copy()
pa["pos"] = pa["receiver_player_id"].map(pidpos).fillna("")
pa["is_te"] = (pa["pos"] == "TE").astype(float)
pa["rz"] = (pa["yardline_100"] <= 20).astype(float)
pa["in10"] = (pa["yardline_100"] <= 10).astype(float)
pa["te"] = pa["is_te"]
pa["te_rz"] = pa["is_te"] * pa["rz"]
pa["te_in10"] = pa["is_te"] * pa["in10"]
pa["te_seam"] = pa["is_te"] * (pa["pass_location"] == "middle").astype(float) * (pa["air_yards"] >= 10).astype(float)
pa["deep"] = pa["is_te"] * (pa["air_yards"] >= 15).astype(float)
pa["te_yds"] = pa["is_te"] * pa["passing_yards"]
pa["te_seam_yds"] = pa["te_seam"] * pa["passing_yards"]

off = pa.groupby(["game_id", "gameday", "posteam"], as_index=False).agg(
    team_pa_pbp=("is_te", "size"), team_te_tgt=("te", "sum"), team_te_rz_tgt=("te_rz", "sum"),
    team_te_in10_tgt=("te_in10", "sum"), team_te_seam_tgt=("te_seam", "sum"),
    team_te_deep_tgt=("deep", "sum"), team_rz_pa=("rz", "sum"))
off["team_te_rz_share"] = off["team_te_rz_tgt"] / off["team_rz_pa"].replace(0, np.nan)
off["team_te_in10_share"] = off["team_te_in10_tgt"] / off["team_rz_pa"].replace(0, np.nan)
off["team_te_tgt_share"] = off["team_te_tgt"] / off["team_pa_pbp"].replace(0, np.nan)
off["team_te_seam_rate"] = off["team_te_seam_tgt"] / off["team_pa_pbp"].replace(0, np.nan)
off = off.sort_values(["gameday", "game_id", "posteam"]).reset_index(drop=True)
for c in ["team_te_rz_share", "team_te_in10_share", "team_te_tgt_share", "team_te_seam_rate"]:
    off[c + "_prior"] = off.groupby("posteam")[c].transform(
        lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())

defp = pa.groupby(["game_id", "gameday", "defteam"], as_index=False).agg(
    def_pa=("is_te", "size"), def_te_seam_tgt=("te_seam", "sum"),
    def_te_seam_yds=("te_seam_yds", "sum"), def_te_tgt=("te", "sum"),
    def_te_yds=("te_yds", "sum"), def_te_rz_tgt=("te_rz", "sum"))
defp["def_seam_rate"] = defp["def_te_seam_tgt"] / defp["def_pa"].replace(0, np.nan)
defp = defp.sort_values(["gameday", "game_id", "defteam"]).reset_index(drop=True)
defp["cum_seam_yds"] = defp["def_te_seam_yds"].cumsum()
defp["cum_pa"] = defp["def_pa"].cumsum()
defp["seam_rate_prior_league"] = defp["cum_seam_yds"].shift(1) / defp["cum_pa"].shift(1).replace(0, np.nan)
defp["res_seam_yds"] = defp["def_te_seam_yds"] - defp["seam_rate_prior_league"] * defp["def_pa"]
defp["opp_te_seam_yds_above_exp_prior"] = defp.groupby("defteam")["res_seam_yds"].transform(
    lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())
defp["opp_te_seam_rate_prior"] = defp.groupby("defteam")["def_seam_rate"].transform(
    lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())

pl = pa[pa["is_te"] == 1].groupby(
    ["game_id", "gameday", "receiver_player_id", "posteam"], as_index=False).agg(
    p_te_tgt=("te", "sum"), p_te_rz=("te_rz", "sum"),
    p_te_seam=("te_seam", "sum"), p_te_deep=("deep", "sum"))
pl = pl.sort_values(["gameday", "game_id", "receiver_player_id"]).reset_index(drop=True)
gpl = pl.groupby("receiver_player_id")
for c in ["p_te_tgt", "p_te_rz", "p_te_seam", "p_te_deep"]:
    pl["cum_" + c] = gpl[c].cumsum()
    pl["prior_" + c] = pl.groupby("receiver_player_id")["cum_" + c].shift(1)
pl["player_te_seam_share_prior"] = (pl["prior_p_te_seam"].fillna(0) + 1.0) / (pl["prior_p_te_tgt"].fillna(0) + 3.0)
pl["player_te_rz_share_prior"] = (pl["prior_p_te_rz"].fillna(0) + 0.5) / (pl["prior_p_te_tgt"].fillna(0) + 2.0)
pl["player_te_deep_share_prior"] = (pl["prior_p_te_deep"].fillna(0) + 1.0) / (pl["prior_p_te_tgt"].fillna(0) + 3.0)
log(f"PBP pass attempts={len(pa)} off={len(off)} def={len(defp)} player-TE={len(pl)}")

part_fs = []
for y in range(2023, 2026):
    p = os.path.join(RAW, f"pbp_participation_{y}.parquet")
    if os.path.exists(p):
        d = pd.read_parquet(p, columns=["nflverse_game_id", "possession_team", "offense_personnel",
                                        "defense_personnel", "defenders_in_box", "defense_man_zone_type"])
        d["season"] = y; part_fs.append(d)
part = pd.concat(part_fs, ignore_index=True) if part_fs else pd.DataFrame()
if len(part):
    part["possession_team"] = tns(part["possession_team"])
    part = part.rename(columns={"nflverse_game_id": "game_id"})
    part = part[part["game_id"].isin(set(gm["game_id"]))].copy()
    part = part.merge(gm[["game_id", "gameday", "home_team", "away_team"]].drop_duplicates("game_id"),
                      on="game_id", how="left")
    part["def_team"] = np.where(part["possession_team"] == part["home_team"], part["away_team"], part["home_team"])
    te_re = re.compile(r"(\d+)\s+TE\b")
    def te_cnt(s):
        return sum(int(n) for n in te_re.findall(s)) if isinstance(s, str) else 0
    lb_re = re.compile(r"(\d+)\s+([A-Z]+)\b")
    def lb_cnt(s):
        if not isinstance(s, str):
            return 0
        return sum(int(n) for n, pos in lb_re.findall(s) if pos in ("ILB", "OLB", "MLB", "LB"))
    u_off = {s: te_cnt(s) for s in part["offense_personnel"].dropna().unique()}
    u_def = {s: lb_cnt(s) for s in part["defense_personnel"].dropna().unique()}
    part["te_cnt"] = part["offense_personnel"].map(u_off).fillna(0)
    part["is12"] = (part["te_cnt"] >= 2).astype(float)
    part["lb_cnt"] = part["defense_personnel"].map(u_def).fillna(0)
    part["lb_light"] = (part["lb_cnt"] <= 2).astype(float)
    part["zone"] = (part["defense_man_zone_type"] == "ZONE_COVERAGE").astype(float)
    p_off = part.groupby(["game_id", "gameday", "possession_team"], as_index=False).agg(
        plays=("is12", "size"), rate12=("is12", "mean"), r12_te=("te_cnt", "mean"))
    p_def = part.groupby(["game_id", "gameday", "def_team"], as_index=False).agg(
        dplays=("lb_light", "size"), lb_light_rate=("lb_light", "mean"),
        lb_cnt_mean=("lb_cnt", "mean"), zone_rate=("zone", "mean"))
    p_off = p_off.sort_values(["gameday", "game_id", "possession_team"]).reset_index(drop=True)
    p_def = p_def.sort_values(["gameday", "game_id", "def_team"]).reset_index(drop=True)
    p_off["team_12p_rate_prior"] = p_off.groupby("possession_team")["rate12"].transform(
        lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())
    p_def["opp_lb_light_rate_prior"] = p_def.groupby("def_team")["lb_light_rate"].transform(
        lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())
    p_def["opp_zone_rate_prior"] = p_def.groupby("def_team")["zone_rate"].transform(
        lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())
    log(f"participation plays={len(part)} team-games={len(p_off)}")
else:
    p_off = p_def = pd.DataFrame()

# --- Clean leaf-free NFL contract table -> TE receiving yards rows ---
d = pd.read_parquet(CLEAN)
te = d[(d["is_te"] == 1) & (d["market"] == "player_reception_yds")].copy()
te["game_date"] = pd.to_datetime(te["date"])
te["ask"] = np.where(te["source"].astype(str) == "kalshi_2026",
                     as_num(te["yes_ask"]), 1.0 / as_num(te["over_decimal"]))
te["vig"] = te["ask"] - as_num(te["market_p"])
te["fee"] = ceil_fee_1c(te["ask"])
te["line_rel"] = as_num(te["line"]) - as_num(te["receiving_yards_ewm5"])
te["log_line"] = np.log(np.clip(as_num(te["line"]), 1.0, 300.0))
te["logit_market"] = logit(as_num(te["market_p"]))
te["date_et"] = pd.to_datetime(te["date"]).dt.strftime("%Y-%m-%d")

def merge_dedup(left, right, left_on, right_on, cols):
    r = right[cols].drop_duplicates(right_on)
    return left.merge(r, left_on=left_on, right_on=right_on, how="left")

te = merge_dedup(te, dg, ["game_id", "opponent"], ["game_id", "def_team"],
                 ["game_id", "def_team", "opp_te_yds_allowed_above_exp_prior",
                  "opp_te_td_allowed_above_exp_prior", "opp_te_yds_allowed_prior"])
te = merge_dedup(te, off, ["game_id", "team"], ["game_id", "posteam"],
                 ["game_id", "posteam", "team_te_rz_share_prior", "team_te_in10_share_prior",
                  "team_te_tgt_share_prior", "team_te_seam_rate_prior"])
te = merge_dedup(te, defp, ["game_id", "opponent"], ["game_id", "defteam"],
                 ["game_id", "defteam", "opp_te_seam_yds_above_exp_prior", "opp_te_seam_rate_prior"])
te = merge_dedup(te, pl, ["game_id", "pid"], ["game_id", "receiver_player_id"],
                 ["game_id", "receiver_player_id", "player_te_seam_share_prior",
                  "player_te_rz_share_prior", "player_te_deep_share_prior"])
if len(p_off):
    te = merge_dedup(te, p_off, ["game_id", "team"], ["game_id", "possession_team"],
                     ["game_id", "possession_team", "team_12p_rate_prior"])
    te = merge_dedup(te, p_def, ["game_id", "opponent"], ["game_id", "def_team"],
                     ["game_id", "def_team", "opp_lb_light_rate_prior", "opp_zone_rate_prior"])
else:
    for c in ["team_12p_rate_prior", "opp_lb_light_rate_prior", "opp_zone_rate_prior"]:
        te[c] = np.nan

# Strictly-causal forward fill: only when target game date > source key last known game date.
def fill_prior(df, col, key_col, src, src_key, src_date_col="gameday"):
    if len(src) == 0 or col not in src.columns:
        return
    s = src.dropna(subset=[col]).sort_values([src_date_col, "game_id"])
    if len(s) == 0:
        return
    last = s.groupby(src_key).agg(val=(col, "last"), last_date=(src_date_col, "max"))
    kv = df[key_col].map(last["val"])
    ld = df[key_col].map(last["last_date"])
    mask = df[col].isna() & kv.notna() & ld.notna() & (df["game_date"] > ld)
    df.loc[mask, col] = kv[mask].astype(float)

for c in ["team_te_rz_share_prior", "team_te_in10_share_prior", "team_te_tgt_share_prior", "team_te_seam_rate_prior"]:
    fill_prior(te, c, "team", off, "posteam")
for c in ["opp_te_seam_yds_above_exp_prior", "opp_te_seam_rate_prior"]:
    fill_prior(te, c, "opponent", defp, "defteam")
for c in ["opp_te_yds_allowed_above_exp_prior", "opp_te_td_allowed_above_exp_prior", "opp_te_yds_allowed_prior"]:
    fill_prior(te, c, "opponent", dg, "def_team")
for c in ["player_te_seam_share_prior", "player_te_rz_share_prior", "player_te_deep_share_prior"]:
    fill_prior(te, c, "pid", pl, "receiver_player_id")
if len(p_off):
    last12 = p_off.sort_values(["gameday", "game_id"]).groupby("possession_team")["team_12p_rate_prior"].last().to_dict()
    lastlb = p_def.sort_values(["gameday", "game_id"]).groupby("def_team")["opp_lb_light_rate_prior"].last().to_dict()
    lastzone = p_def.sort_values(["gameday", "game_id"]).groupby("def_team")["opp_zone_rate_prior"].last().to_dict()
    m26 = te["nfl_season"] == 2026
    te.loc[m26, "team_12p_rate_prior"] = te.loc[m26, "team_12p_rate_prior"].fillna(te.loc[m26, "team"].map(last12))
    te.loc[m26, "opp_lb_light_rate_prior"] = te.loc[m26, "opp_lb_light_rate_prior"].fillna(te.loc[m26, "opponent"].map(lastlb))
    te.loc[m26, "opp_zone_rate_prior"] = te.loc[m26, "opp_zone_rate_prior"].fillna(te.loc[m26, "opponent"].map(lastzone))

# Creative t2735u TE mismatch interaction terms (strictly prior inputs).
te["te_rz_x_opp_te_td_weak"] = te["team_te_rz_share_prior"] * te["opp_te_td_allowed_above_exp_prior"]
te["seam_x_opp_lb_weak"] = te["player_te_seam_share_prior"] * te["opp_te_seam_yds_above_exp_prior"]
te["twelve_x_opp_te_weak"] = te["team_12p_rate_prior"] * te["opp_te_yds_allowed_above_exp_prior"]
te["te_rz_x_opp_lb_light"] = te["team_te_rz_share_prior"] * te["opp_lb_light_rate_prior"]
te["player_seam_x_team12"] = te["player_te_seam_share_prior"] * te["team_12p_rate_prior"]
te["player_rz_x_opp_td"] = te["player_te_rz_share_prior"] * te["opp_te_td_allowed_above_exp_prior"]

NEW_CORE = ["team_te_rz_share_prior", "team_te_in10_share_prior", "team_te_tgt_share_prior",
            "team_te_seam_rate_prior", "team_12p_rate_prior", "opp_te_yds_allowed_above_exp_prior",
            "opp_te_td_allowed_above_exp_prior", "opp_te_seam_yds_above_exp_prior",
            "opp_lb_light_rate_prior", "player_te_rz_share_prior",
            "player_te_seam_share_prior", "player_te_deep_share_prior", "opp_zone_rate_prior"]
NEW_CREAT = ["te_rz_x_opp_te_td_weak", "seam_x_opp_lb_weak", "twelve_x_opp_te_weak",
             "te_rz_x_opp_lb_light", "player_seam_x_team12", "player_rz_x_opp_td"]
BASE_FEATS = ["targets_ewm5", "targets_ewm10", "receiving_yards_ewm5", "receiving_yards_ewm10",
              "receptions_ewm5", "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5",
              "wopr_ewm5", "receiving_air_yards_ewm5", "route_participation_ewm5", "adot_ewm5",
              "rz_targets_ewm5", "rz_target_share_ewm5", "inside5_targets_ewm5",
              "inside5_target_share_ewm5", "rec_epa_per_target_ewm5", "games_played_prior",
              "team_pass_rate_ewm5", "team_implied_total", "abs_spread", "total_line",
              "home_flag", "dome", "wind_mph", "div_game", "line", "log_line", "line_rel",
              "opp_def_pass_epa_per_play_ewm5"]
FEAT_SETS = {
    "M_PLATT": ["logit_market"],
    "M_CLEAN": ["logit_market"] + BASE_FEATS,
    "M_TECORE": ["logit_market"] + BASE_FEATS + NEW_CORE,
    "M_FULL": ["logit_market"] + BASE_FEATS + NEW_CORE + NEW_CREAT,
}
log(f"TE rec rows={len(te)} (2023={int((te.nfl_season==2023).sum())}, 2024={int((te.nfl_season==2024).sum())}, "
    f"2025={int((te.nfl_season==2025).sum())}, 2026={int((te.nfl_season==2026).sum())})")

# ---------------------------------------------------------------------------
# 2. Anchored logistic models + F1/F2 walk-forward + cluster bootstrap + BH/Holm
# ---------------------------------------------------------------------------
from sklearn.linear_model import LogisticRegression

def fit_logit(tr, cols, C=0.1, equalize_player_game=True):
    X = tr[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    X = np.where(np.isnan(X), med, X)
    mu = X.mean(axis=0); sd = X.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((X - mu) / sd, -8.0, 8.0)
    ycol = "y" if "y" in tr.columns else "at_td_yes"
    sw = None
    if equalize_player_game:
        cnt = tr.groupby(["gid", "pid"])[ycol].transform("size").to_numpy(float)
        sw = 1.0 / np.maximum(cnt, 1.0)
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(Z, tr[ycol].to_numpy(float), sample_weight=sw)
    return {"cols": cols, "med": med, "mu": mu, "sd": sd, "lr": lr}

def pred_logit(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    X = np.where(np.isnan(X), model["med"], X)
    Z = np.clip((X - model["mu"]) / model["sd"], -8.0, 8.0)
    return model["lr"].predict_proba(Z)[:, 1]

def bh_adjust(pvals):
    p = np.asarray(pvals, float); m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = p[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(m); out[order] = np.minimum(q, 1.0)
    return out

def holm_adjust(pvals):
    p = np.asarray(pvals, float); m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = p[order] * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    out = np.empty(m); out[order] = np.minimum(q, 1.0)
    return out

def boot_mean_delta(delta_rows, clusters, B=2000, seed=20261225):
    d = np.asarray(delta_rows, float)
    point = float(np.mean(d)) if len(d) else None
    if len(d) == 0:
        return point, [None, None], 1.0
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    csum = np.bincount(codes, weights=d, minlength=C)
    ccnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = csum[idx].sum(axis=1); den = ccnt[idx].sum(axis=1)
    draws = num / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0

def boot_ratio(num_rows, den_rows, clusters, B=2000, seed=20261225):
    num = np.asarray(num_rows, float); den = np.asarray(den_rows, float)
    ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den, clusters = num[ok], den[ok], np.asarray(clusters)[ok]
    if len(num) == 0 or den.sum() <= 0:
        return None, [None, None], 1.0
    point = float(num.sum() / den.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    nsum = np.bincount(codes, weights=num, minlength=C)
    dsum = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nd = dsum[idx].sum(axis=1)
    draws = nsum[idx].sum(axis=1) / np.where(nd > 0, nd, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0

VARIANT_ORDER = ["M_PLATT", "M_CLEAN", "M_TECORE", "M_FULL"]
FOLDS = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
hist = te[te["nfl_season"].isin([2023, 2024, 2025]) & te["y"].notna() &
          te["vig"].le(0.05) & te["ask"].gt(0) & te["ask"].lt(1)].copy()

formal_cells = []
fold_summaries = {}
oos_primary = []
model_store = {}
for fold, train_seasons, test_season in FOLDS:
    tr = hist[hist["nfl_season"].isin(train_seasons)].copy()
    te_ = hist[(hist["nfl_season"] == test_season) &
               (hist["ask"] >= 0.35) & (hist["ask"] <= 0.65)].copy()
    gid_overlap = len(set(tr["gid"].astype(str)) & set(te_["gid"].astype(str)))
    assert gid_overlap == 0, f"gid overlap {fold}"
    fold_summaries[fold] = {
        "train_seasons": train_seasons, "test_season": test_season,
        "n_train_rows": int(len(tr)), "n_train_games": int(tr["gid"].nunique()),
        "n_test_band_rows": int(len(te_)), "n_test_games": int(te_["gid"].nunique()),
        "n_test_dates": int(te_["date_et"].nunique()), "gid_overlap": gid_overlap,
        "test_hit_rate": float(te_["y"].mean()), "variants": {},
    }
    y = te_["y"].to_numpy(float)
    pm = te_["market_p"].to_numpy(float)
    ask = te_["ask"].to_numpy(float)
    fee = te_["fee"].to_numpy(float)
    gid_cl = te_["gid"].astype(str).to_numpy()
    date_cl = te_["date_et"].astype(str).to_numpy()
    for vname in VARIANT_ORDER:
        cols = FEAT_SETS[vname]
        mdl = fit_logit(tr, cols, C=0.1, equalize_player_game=True)
        model_store[(fold, vname)] = mdl
        p = pred_logit(mdl, te_)
        sel = p >= (ask + fee)
        bm, bmod = brier(pm, y), brier(p, y)
        lm, lmod = logloss(pm, y), logloss(p, y)
        d_brier = (y - pm) ** 2 - (y - p) ** 2
        d_ll = (-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))) - \
               (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
        fold_summaries[fold]["variants"][vname] = {
            "n_features": len(cols), "brier_market": bm, "brier_model": bmod,
            "delta_brier": bm - bmod, "logloss_market": lm, "logloss_model": lmod,
            "delta_logloss": lm - lmod,
            "n_selected": int(sel.sum()), "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
            "mean_p_model_minus_ask": float(np.mean(p - ask)),
        }
        for metric, d, base_m, mod_m in [("brier", d_brier, bm, bmod),
                                          ("logloss", d_ll, lm, lmod)]:
            for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                seed = 20261225 + len(formal_cells)
                eff, ci, ple0 = boot_mean_delta(d, clvals, B=2000, seed=seed)
                formal_cells.append({
                    "family": "hist_te_rec_b1", "fold": fold, "variant": vname,
                    "metric": metric, "cluster": clname, "n": int(len(y)),
                    "market_metric": float(base_m), "model_metric": float(mod_m),
                    "effect": float(eff), "ci95": ci, "p_one_sided": float(ple0),
                })
        num_sel = y[sel] - ask[sel] - fee[sel]
        den_sel = ask[sel] + fee[sel]
        for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
            seed = 20261225 + len(formal_cells)
            roi, ci, ple0 = boot_ratio(num_sel, den_sel, clvals[sel], B=2000, seed=seed)
            formal_cells.append({
                "family": "selection_roi_te_rec", "fold": fold, "variant": vname,
                "metric": "roi_post_fee_1contract", "cluster": clname,
                "n": int(len(y)), "n_selected": int(sel.sum()),
                "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
                "effect": roi, "ci95": ci,
                "p_one_sided": float(ple0) if roi is not None else 1.0,
            })
        if vname == "M_FULL":
            tmp = pd.DataFrame({
                "fold": fold, "gid": gid_cl, "pid": te_["pid"].astype(str).to_numpy(),
                "date_et": date_cl, "y": y, "market_p": pm, "p_model": p,
                "ask": ask, "fee": fee, "selected": sel,
                "line": te_["line"].to_numpy(float),
            })
            oos_primary.append(tmp)
    log(f"{fold}: train_rows={len(tr)} test_band={len(te_)} hit={te_['y'].mean():.4f} "
        f"gid_overlap={gid_overlap}")

pvals = [c["p_one_sided"] for c in formal_cells]
q_bh = bh_adjust(pvals); q_holm = holm_adjust(pvals)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb); c["q_holm"] = float(qh)
    c["positive_ci_and_q05_bh"] = bool(c["effect"] is not None and c["effect"] > 0 and
                                        c["ci95"][0] is not None and c["ci95"][0] > 0 and qb <= 0.05)
log(f"formal cells={len(formal_cells)} BH q<=0.05: {int(np.sum(q_bh<=0.05))} "
    f"Holm q<=0.05: {int(np.sum(q_holm<=0.05))}")

# ---------------------------------------------------------------------------
# 3. ATTD causal TE panel (diagnostic only: no real ATTD market prices exist)
# ---------------------------------------------------------------------------
attd = w[(w["pos"] == "TE") & w["season"].between(2023, 2026) & w["gameday"].notna()].copy()
attd["gid"] = attd["game_id"].astype(str)
attd["game_date"] = pd.to_datetime(attd["gameday"])
attd["date_et"] = attd["game_date"].dt.strftime("%Y-%m-%d")
attd = attd.sort_values(["gameday", "game_id", "player_id"]).reset_index(drop=True)
attd["at_games_prior"] = attd.groupby("player_id").cumcount()
gp = attd.groupby("player_id", sort=False)
for c in ["targets", "receptions", "receiving_yards", "receiving_tds", "rushing_yards"]:
    attd["at_" + c + "_ewm5"] = gp[c].transform(
        lambda s: s.shift(1).ewm(span=5, min_periods=1, adjust=False).mean())
attd["at_td_yes"] = ((attd["receiving_tds"] + attd["rushing_tds"]) > 0).astype(float)
gp2 = attd.groupby("player_id", sort=False)
attd["at_td_rate_ewm10"] = gp2["at_td_yes"].transform(
    lambda s: s.shift(1).ewm(span=10, min_periods=1, adjust=False).mean())
attd = merge_dedup(attd, off, ["game_id", "team"], ["game_id", "posteam"],
                   ["game_id", "posteam", "team_te_rz_share_prior", "team_te_in10_share_prior",
                    "team_te_tgt_share_prior", "team_te_seam_rate_prior"])
attd = merge_dedup(attd, dg, ["game_id", "opponent_team"], ["game_id", "def_team"],
                   ["game_id", "def_team", "opp_te_yds_allowed_above_exp_prior",
                    "opp_te_td_allowed_above_exp_prior"])
attd = merge_dedup(attd, defp, ["game_id", "opponent_team"], ["game_id", "defteam"],
                   ["game_id", "defteam", "opp_te_seam_yds_above_exp_prior"])
attd = merge_dedup(attd, pl, ["game_id", "player_id"], ["game_id", "receiver_player_id"],
                   ["game_id", "receiver_player_id", "player_te_seam_share_prior",
                    "player_te_rz_share_prior", "player_te_deep_share_prior"])
if len(p_off):
    attd = merge_dedup(attd, p_off, ["game_id", "team"], ["game_id", "possession_team"],
                       ["game_id", "possession_team", "team_12p_rate_prior"])
    attd = merge_dedup(attd, p_def, ["game_id", "opponent_team"], ["game_id", "def_team"],
                       ["game_id", "def_team", "opp_lb_light_rate_prior", "opp_zone_rate_prior"])
else:
    for c in ["team_12p_rate_prior", "opp_lb_light_rate_prior", "opp_zone_rate_prior"]:
        attd[c] = np.nan
attd = attd.merge(gm[["game_id", "home_team", "away_team", "spread_line", "total_line"]].drop_duplicates("game_id"),
                  on="game_id", how="left")
attd["is_home_at"] = (attd["team"] == attd["home_team"]).astype(float)
attd["team_spread_at"] = np.where(attd["is_home_at"] == 1, attd["spread_line"], -attd["spread_line"])
attd["team_implied_total_at"] = attd["total_line"] / 2.0 - attd["team_spread_at"] / 2.0
for c in ["team_te_rz_share_prior", "team_te_in10_share_prior", "team_te_tgt_share_prior", "team_te_seam_rate_prior"]:
    fill_prior(attd, c, "team", off, "posteam")
for c in ["opp_te_yds_allowed_above_exp_prior", "opp_te_td_allowed_above_exp_prior"]:
    fill_prior(attd, c, "opponent_team", dg, "def_team")
fill_prior(attd, "opp_te_seam_yds_above_exp_prior", "opponent_team", defp, "defteam")
for c in ["player_te_seam_share_prior", "player_te_rz_share_prior", "player_te_deep_share_prior"]:
    fill_prior(attd, c, "player_id", pl, "receiver_player_id")
if len(p_off):
    m26a = attd["season"] == 2026
    attd.loc[m26a, "team_12p_rate_prior"] = attd.loc[m26a, "team_12p_rate_prior"].fillna(attd.loc[m26a, "team"].map(last12))
    attd.loc[m26a, "opp_lb_light_rate_prior"] = attd.loc[m26a, "opp_lb_light_rate_prior"].fillna(attd.loc[m26a, "opponent_team"].map(lastlb))
    attd.loc[m26a, "opp_zone_rate_prior"] = attd.loc[m26a, "opp_zone_rate_prior"].fillna(attd.loc[m26a, "opponent_team"].map(lastzone))
attd["te_rz_x_opp_te_td_weak"] = attd["team_te_rz_share_prior"] * attd["opp_te_td_allowed_above_exp_prior"]
attd["player_rz_x_opp_td"] = attd["player_te_rz_share_prior"] * attd["opp_te_td_allowed_above_exp_prior"]
ATTD_FEATS = ["at_targets_ewm5", "at_receptions_ewm5", "at_receiving_yards_ewm5",
              "at_receiving_tds_ewm5", "at_td_rate_ewm10", "at_games_prior",
              "team_te_rz_share_prior", "team_te_in10_share_prior", "team_12p_rate_prior",
              "opp_te_td_allowed_above_exp_prior", "opp_te_yds_allowed_above_exp_prior",
              "opp_te_seam_yds_above_exp_prior", "opp_lb_light_rate_prior",
              "player_te_rz_share_prior", "player_te_seam_share_prior", "opp_zone_rate_prior",
              "team_implied_total_at", "team_spread_at", "is_home_at",
              "te_rz_x_opp_te_td_weak", "player_rz_x_opp_td"]
attd_hist = attd[attd["season"].between(2023, 2025) & attd["gameday"].notna()].copy()
attd_cells = []
attd_summary = {}
for fold, train_seasons, test_season in FOLDS:
    tr = attd_hist[attd_hist["season"].isin(train_seasons)].copy()
    te_ = attd_hist[attd_hist["season"] == test_season].copy()
    base_rate = float(tr["at_td_yes"].mean())
    mdl = fit_logit(tr, ATTD_FEATS, C=0.1, equalize_player_game=False)
    p = pred_logit(mdl, te_)
    y = te_["at_td_yes"].to_numpy(float)
    base = np.full(len(y), base_rate)
    bm, bmod = brier(base, y), brier(p, y)
    lm, lmod = logloss(base, y), logloss(p, y)
    d_b = (y - base) ** 2 - (y - p) ** 2
    d_l = (-(y * np.log(np.clip(base, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - base, 1e-6, 1 - 1e-6)))) - \
          (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
    attd_summary[fold] = {
        "train_seasons": train_seasons, "test_season": test_season,
        "n_train": int(len(tr)), "n_test": int(len(y)),
        "train_td_rate": base_rate, "test_td_rate": float(y.mean()),
        "brier_base_rate": bm, "brier_model": bmod, "delta_brier": bm - bmod,
        "logloss_base_rate": lm, "logloss_model": lmod, "delta_logloss": lm - lmod,
        "gid_overlap": len(set(tr["gid"].astype(str)) & set(te_["gid"].astype(str))),
    }
    for metric, d in [("brier", d_b), ("logloss", d_l)]:
        for clname, clvals in [("gid", te_["gid"].astype(str).to_numpy()),
                               ("date_et", te_["date_et"].astype(str).to_numpy())]:
            eff, ci, ple0 = boot_mean_delta(d, clvals, B=2000, seed=20261225 + 1000 + len(attd_cells))
            attd_cells.append({"family": "attd_diag_no_market", "fold": fold, "variant": "M_ATTD_LOGIT",
                               "metric": metric, "cluster": clname, "n": int(len(y)),
                               "effect": float(eff), "ci95": ci, "p_one_sided": float(ple0)})
if attd_cells:
    qb = bh_adjust([c["p_one_sided"] for c in attd_cells])
    qh = holm_adjust([c["p_one_sided"] for c in attd_cells])
    for c, a, b in zip(attd_cells, qb, qh):
        c["q_bh"] = float(a); c["q_holm"] = float(b)
# 2026 week-16 HOU_PHI ATTD diagnostic example
attd_2026 = attd[(attd["season"] == 2026) & (attd["week"] == 16) & (attd["game_id"] == "2026_16_HOU_PHI")].copy()
attd_2026_rows = []
if len(attd_2026):
    tr_all = attd_hist[attd_hist["season"].between(2023, 2025)].copy()
    mdl_all = fit_logit(tr_all, ATTD_FEATS, C=0.1, equalize_player_game=False)
    attd_2026["p_model_at"] = pred_logit(mdl_all, attd_2026)
    attd_2026_rows = attd_2026[["player_id", "team", "targets", "receiving_yards", "at_td_yes", "p_model_at"]].round(4).to_dict("records")
log(f"ATTD diagnostic rows 2023-2025={len(attd_hist)} (TD rate={attd_hist['at_td_yes'].mean():.4f}), 2026 wk16 HOU_PHI TE={len(attd_2026)}")

# ---------------------------------------------------------------------------
# 4. F3 Dec-2026 real-quote coverage audit + derived 2026 TE Kalshi asks
# ---------------------------------------------------------------------------
import duckdb
qtl_glob = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet").replace("\\", "/")
con = duckdb.connect()
q_all = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates,
 count(DISTINCT (CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS snapshot_et_dates
 FROM read_parquet('{qtl_glob}', union_by_name=true)"""
qa = con.execute(q_all).fetchdf().iloc[0].to_dict()
q_sport = f"""SELECT sport, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{qtl_glob}', union_by_name=true) GROUP BY sport ORDER BY rows DESC"""
sport_df = con.execute(q_sport).fetchdf()
q_nfl = f"""SELECT series, market_type, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{qtl_glob}', union_by_name=true) WHERE sport='NFL' GROUP BY 1,2 ORDER BY rows DESC"""
nfl_series_df = con.execute(q_nfl).fetchdf()
con.close()
nfl_series = nfl_series_df.to_dict("records")
nfl_prop_series = [r for r in nfl_series if str(r.get("market_type", "")).lower() in ("prop_points", "prop_rebounds", "prop_assists", "prop_reception_yds", "prop_rec_yds", "prop_anytime_td", "prop_tds") or "PROP" in str(r.get("series", "")).upper()]

n_res = 0; n_res_yesno = 0; n_res_nfl = 0; res_prefix = {}
with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
    for line in fh:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        n_res += 1
        if r.get("result") in ("yes", "no"):
            n_res_yesno += 1
        tk = str(r.get("ticker", ""))
        pref = tk.split("-")[0] if tk else ""
        res_prefix[pref] = res_prefix.get(pref, 0) + 1
        if "NFL" in tk.upper():
            n_res_nfl += 1

k26 = te[te["source"].astype(str) == "kalshi_2026"].copy()
k26["spread"] = as_num(k26["kalshi_spread"])
k26["fetched_dt"] = pd.to_datetime(k26["fetched_at"], utc=True, errors="coerce")
k26["start_dt"] = pd.to_datetime(k26["start_utc"], utc=True, errors="coerce")
k26["pregame_ok"] = k26["fetched_dt"] < k26["start_dt"]
k26["ask_minus_inv_over"] = as_num(k26["yes_ask"]) - (1.0 / as_num(k26["over_decimal"]))
k26_spread_ok = k26[k26["spread"] <= 0.05 + 1e-9].copy()
k26_band = k26[(k26["ask"] >= 0.35) & (k26["ask"] <= 0.65)].copy()
k26_band_spread = k26_spread_ok[(k26_spread_ok["ask"] >= 0.35) & (k26_spread_ok["ask"] <= 0.65)].copy()

# Fit 2023-2025 M_FULL and predict 2026 TE receiving-yards asks.
tr_f3 = hist[hist["nfl_season"].between(2023, 2025)].copy()
mdl_f3 = fit_logit(tr_f3, FEAT_SETS["M_FULL"], C=0.1, equalize_player_game=True)
k26["p_model"] = pred_logit(mdl_f3, k26)
k26_band_spread["p_model"] = pred_logit(mdl_f3, k26_band_spread)
k26_bs = k26_band_spread.copy()
k26_bs["sel"] = k26_bs["p_model"] >= (k26_bs["ask"] + k26_bs["fee"])
f3_pricing = {
    "te_rec_rows_all_dates": int(len(k26)), "et_dates": int(k26["date_et"].nunique()),
    "games": int(k26["gid"].nunique()),
    "dates_list": sorted(k26["date_et"].unique().tolist()),
    "pregame_ok_rows": int(k26["pregame_ok"].sum()),
    "max_abs_yes_ask_minus_inverse_over_decimal": float(np.nanmax(np.abs(k26["ask_minus_inv_over"]))),
    "spread_le_0_05_rows": int(len(k26_spread_ok)),
    "band_35_65_rows": int(len(k26_band)),
    "band_and_spread_le_0_05_rows": int(len(k26_band_spread)),
    "band_and_spread_games": int(k26_band_spread["gid"].nunique()),
    "band_and_spread_dates": int(k26_band_spread["date_et"].nunique()),
    "brier_mid": brier(k26_bs["market_p"].to_numpy(float), (k26_bs["y"].fillna(-1).to_numpy(float) if k26_bs["y"].notna().any() else np.array([]))) if k26_bs["y"].notna().any() else None,
    "mean_ask": float(k26_bs["ask"].mean()) if len(k26_bs) else None,
    "mean_mid": float(k26_bs["market_p"].mean()) if len(k26_bs) else None,
    "mean_p_model_minus_ask": float((k26_bs["p_model"] - k26_bs["ask"]).mean()) if len(k26_bs) else None,
    "n_selected_p_ge_ask_plus_fee": int(k26_bs["sel"].sum()) if len(k26_bs) else 0,
    "settled_rows_available": 0,
}

# Grade only the single settled 2026 wk16 game (HOU_PHI); all other week-16 rows ungraded.
h26 = w[(w["season"] == 2026) & (w["week"] == 16) & (w["game_id"] == "2026_16_HOU_PHI") &
        (w["pos"] == "TE")][["player_id", "team", "receiving_yards", "receiving_tds"]].drop_duplicates("player_id").copy()
h26 = h26.rename(columns={"player_id": "pid", "receiving_yards": "actual_yds"})
kh = k26[(k26["gid"] == "2026_16_HOU_PHI") & (k26["spread"] <= 0.05 + 1e-9) &
         (k26["ask"] >= 0.35) & (k26["ask"] <= 0.65)].merge(h26, on="pid", how="left")
n_dnp_drop = int(kh["actual_yds"].isna().sum())
kh = kh[kh["actual_yds"].notna()].copy()
f3_settled = {"game_id": "2026_16_HOU_PHI", "n_band_spread_rows": int(len(kh)),
              "n_dnp_dropped": n_dnp_drop, "n_dates": 1,
              "n_games": 1, "n_players": int(kh["pid"].nunique())}
if len(kh):
    kh["y"] = (kh["actual_yds"] > kh["line"]).astype(float)
    kh["p_model"] = pred_logit(mdl_f3, kh)
    kh["sel"] = kh["p_model"] >= (kh["ask"] + kh["fee"])
    ns = int(kh["sel"].sum())
    roi = None
    if ns > 0:
        num = kh.loc[kh["sel"], "y"] - kh.loc[kh["sel"], "ask"] - kh.loc[kh["sel"], "fee"]
        den = kh.loc[kh["sel"], "ask"] + kh.loc[kh["sel"], "fee"]
        roi = float(num.sum() / den.sum())
    f3_settled.update({
        "hit_rate": float(kh["y"].mean()),
        "brier_mid": brier(kh["market_p"].to_numpy(float), kh["y"].to_numpy(float)),
        "brier_model": brier(kh["p_model"].to_numpy(float), kh["y"].to_numpy(float)),
        "delta_brier_mid_minus_model": brier(kh["market_p"].to_numpy(float), kh["y"].to_numpy(float)) - brier(kh["p_model"].to_numpy(float), kh["y"].to_numpy(float)),
        "mean_ask": float(kh["ask"].mean()), "mean_p_model": float(kh["p_model"].mean()),
        "n_selected": ns, "roi_post_fee_1contract_selected": roi,
        "rows": kh[["pid", "line", "actual_yds", "y", "ask", "market_p", "p_model", "sel"]].round(4).to_dict("records"),
    })
f3_pricing["settled_rows_available"] = int(len(kh))

f3_audit = {
    "quote_time_log": {
        "n_files": len(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet"))),
        "rows": int(qa["rows"]), "tickers": int(qa["tickers"]),
        "et_dates": int(qa["et_dates"]), "snapshot_et_dates": int(qa["snapshot_et_dates"]),
        "sport_rows": sport_df.to_dict("records"),
        "nfl_series": nfl_series,
        "nfl_prop_series": nfl_prop_series,
    },
    "results_jsonl": {"rows": int(n_res), "yesno_rows": int(n_res_yesno),
                      "nfl_ticker_rows": int(n_res_nfl), "prefixes": res_prefix},
    "global_f3_coverage_gate_15dates_23klegs": bool(qa["et_dates"] >= 15 and qa["tickers"] >= 23000 and n_res_yesno >= 23000),
    "nfl_te_prop_real_ask_f3_coverage_gate": False,
    "f3_gate_certifiable": False,
    "f3_gate_reason": "quote_time_log has 23 ET dates/65,198 tickers globally, but NFL has only KXNFLGAME/SPREAD/TOTAL (0 NFL player-prop series) and results.jsonl has 0 NFL rows; derived 2026 Kalshi TE rec panel covers only 5 ET dates (Dec 24-28) with 1 settled game (HOU_PHI, 8 band+spread rows). No 15+ ET-date settled NFL TE prop real-ask F3 panel exists.",
    "derived_2026_te_rec": f3_pricing,
    "settled_hou_phi_diagnostic": f3_settled,
}
log(f"F3: quote_time_log rows={qa['rows']} tickers={qa['tickers']} et_dates={qa['et_dates']}; "
    f"2026 TE rec rows={len(k26)} band+spread={len(k26_band_spread)} settled HOU_PHI band+spread={len(kh)}")

# ---------------------------------------------------------------------------
# 5. Maker fill-conditional simulation check (CoS-064 Guardrail 3)
# ---------------------------------------------------------------------------
sys.path.insert(0, HERE)
import maker_fill_simulator as mfs
shadow_path = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
sh = mfs.standardize_shadow_cache(shadow_path)
sport_counts = {str(k): int(v) for k, v in sh["sport"].value_counts().items()}
nfl_sh = sh[sh["sport"].astype(str).str.upper() == "NFL"]
matched_tickers = len(set(sh["ticker"].astype(str)) & set(k26["ticker"].astype(str)))
maker_sim = {
    "shadow_path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "rows": int(len(sh)), "sport_counts": sport_counts,
    "nfl_rows": int(len(nfl_sh)),
    "slate_dates_total": int(sh["slate_date"].astype(str).nunique()),
    "matched_2026_te_tickers": int(matched_tickers),
    "maker_roi_claim_possible": False,
    "note": "shadow_sim.parquet has 0 NFL rows and 0 matching 2026 TE tickers; no fill-conditional maker ROI or adverse-selection claim is possible. Raw shadow_quotes.db was not opened (offloaded).",
}
log(f"maker_sim: rows={len(sh)} sports={sport_counts} nfl_rows={len(nfl_sh)} matched_te_tickers={matched_tickers}")

# ---------------------------------------------------------------------------
# 6. Frozen evaluator + blind recompute on primary OOS selected Hidden Locks
# ---------------------------------------------------------------------------
import frozen_evaluator as fe
oos_band = pd.concat(oos_primary, ignore_index=True)
sel_rows = oos_band[oos_band["selected"]].copy()
pred = pd.DataFrame({
    "y": sel_rows["y"].astype(float).to_numpy(),
    "date": sel_rows["date_et"].astype(str).to_numpy(),
    "p_market": sel_rows["ask"].astype(float).to_numpy(),
    "p_model": sel_rows["p_model"].astype(float).to_numpy(),
    "gid": sel_rows["gid"].astype(str).to_numpy(),
    "split": "test",
})
fe_summary = {}
blind_summary = {"result": "NOT_RUN", "blocks": [], "notes": []}
blind_claims = {}
try:
    pred.to_parquet(TMP_PREDS, index=False)
    colmap_fe = fe.resolve_columns(pred)
    fe_raw = fe.evaluate(pred, colmap_fe, liquidity="taker", fee_series="standard", stake="contract", B=2000)
    fe_summary = {
        "n": int(fe_raw.get("n", 0)),
        "hit_rate": fe_raw.get("hit_rate"),
        "brier_model": fe_raw.get("brier_model"),
        "log_loss": fe_raw.get("log_loss"),
        "brier_ask_price_not_B1": fe_raw.get("brier_market"),
        "brier_skill_vs_ask_price_not_B1": fe_raw.get("brier_skill_vs_market"),
        "ece_10bin": fe_raw.get("ece_10bin"),
        "roi_pre_fee": fe_raw.get("roi_pre_fee"),
        "roi_post_fee": fe_raw.get("roi_post_fee"),
        "roi_post_fee_boot95_row": fe_raw.get("roi_post_fee_boot95_row"),
        "roi_post_fee_boot95_cluster_gid": fe_raw.get("roi_post_fee_boot95_cluster"),
        "p_value_roi_post_fee_le0": fe_raw.get("p_value_roi_post_fee_le0"),
        "cluster_col": fe_raw.get("cluster_col"),
        "n_clusters": fe_raw.get("n_clusters"),
        "stake": fe_raw.get("stake"),
        "note": "p_market passed to frozen_evaluator is the executable ask (for ROI); brier_ask_price_not_B1 is NOT the B1_market_close benchmark; formal B1 comparisons are in walk_forward cells.",
    }
    blind_claims = {
        "n": int(fe_raw["n"]),
        "hit_rate": float(fe_raw["hit_rate"]),
        "brier_model": float(fe_raw["brier_model"]),
        "log_loss": float(fe_raw["log_loss"]),
        "roi_pre_fee": float(fe_raw["roi_pre_fee"]),
        "roi_post_fee": float(fe_raw["roi_post_fee"]),
    }
except Exception:
    if os.path.exists(TMP_PREDS):
        os.remove(TMP_PREDS)
    raise
log(f"frozen_evaluator selected OOS n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} roi_post_fee={fe_summary.get('roi_post_fee')}")

# ---------------------------------------------------------------------------
# 7. Gates, blind recompute, JSON/MD artifacts, 5-line MASTER_FINDINGS append
# ---------------------------------------------------------------------------
def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if (not np.isfinite(f)) else f
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if o is pd.NaT:
        return None
    return o

def write_json(obj):
    with open(OUT_JSON, "w") as fh:
        json.dump(jsonable(obj), fh, indent=2, allow_nan=False)

cell_map = {(c["family"], c["fold"], c["variant"], c["metric"], c["cluster"]): c for c in formal_cells}
def cget(fam, fold, variant, metric, cluster):
    return cell_map.get((fam, fold, variant, metric, cluster))

strict_variant_pass = {}
for v in VARIANT_ORDER:
    ok = True
    for fold in ("F1", "F2"):
        for metric in ("brier", "logloss"):
            for cl in ("gid", "date_et"):
                c = cget("hist_te_rec_b1", fold, v, metric, cl)
                ok = ok and bool(c and c["effect"] is not None and c["effect"] > 0 and
                                 c["ci95"][0] is not None and c["ci95"][0] > 0 and c["q_bh"] <= 0.05)
    strict_variant_pass[v] = ok
hist_b1_beats_f1_f2 = bool(any(strict_variant_pass.values()))
hist_sig_cells = [c for c in formal_cells if c["family"] == "hist_te_rec_b1" and c["positive_ci_and_q05_bh"]]
sel_sig_cells = [c for c in formal_cells if c["family"] == "selection_roi_te_rec" and c["positive_ci_and_q05_bh"]]
attd_sig_cells = [c for c in attd_cells if c.get("q_bh", 1.0) <= 0.05 and c["effect"] is not None and c["effect"] > 0
                  and c["ci95"][0] is not None and c["ci95"][0] > 0]
f3_roi_positive_gate = False  # F3 coverage gate not certifiable: 1 settled game, 5 dates
f3_gate_certifiable = bool(f3_audit["f3_gate_certifiable"])
deployable_fix = bool(hist_b1_beats_f1_f2)
edge = bool(hist_b1_beats_f1_f2 and f3_gate_certifiable and f3_roi_positive_gate)
verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

source_counts = {str(k): int(v) for k, v in te["source"].astype(str).value_counts().items()}
hist_band = hist[(hist["ask"] >= 0.35) & (hist["ask"] <= 0.65)]
feature_cov = {}
for season in (2023, 2024, 2025, 2026):
    sub = te[te["nfl_season"] == season]
    feature_cov[str(season)] = {c: float(sub[c].notna().mean()) for c in NEW_CORE + NEW_CREAT if c in sub.columns}
result = {
    "study_id": "FBQ-522",
    "title": "NFL Tight-End Red-Zone Target Share & Seam-Route Mismatch vs Linebacker-Weak Defenses (ATTD + Rec-Yds YES)",
    "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
    "verdict": verdict,
    "gates": {
        "b1_market_close_required": True,
        "hist_b1_beats_f1_f2_both_metrics_both_clusters_bh_q05": hist_b1_beats_f1_f2,
        "strict_variant_pass": strict_variant_pass,
        "hist_significant_cells_bh_q05": int(len(hist_sig_cells)),
        "selection_significant_cells_bh_q05": int(len(sel_sig_cells)),
        "f3_real_ask_coverage_gate": f3_gate_certifiable,
        "f3_roi_positive_gate": f3_roi_positive_gate,
        "attd_real_market_benchmark_available": False,
        "attd_gate_eligible": False,
        "maker_sim_gate_eligible": False,
        "deployable_fix": deployable_fix,
        "edge": edge,
        "verdict": verdict,
        "reason": "No TE red-zone/seam mismatch model strictly beats B1_market_close OOS on F1 & F2 Brier/log-loss with BH q<=0.05, and F3 certifiable 15+ ET-date settled NFL TE prop real-ask coverage does not exist in allowed inputs.",
    },
    "guards": {
        "research_only": True,
        "live_wiring": False,
        "sqlite_opened": [],
        "translated_main_fair_used": 0,
        "translated_columns_present": [c for c in te.columns if "translated" in c.lower()],
        "historical_ask": "book_2023_2025 real-vig ask = 1/over_decimal; benchmark market_p = consensus_main fair",
        "f3_ask": "derived kalshi_2026 real yes_ask; benchmark market_p = (yes_bid+yes_ask)/2; spread<=0.05",
        "et_slate_dates": "historical clean dates are ET game dates; quote_time_log game_start_utc converted to America/New_York",
        "nov_28_29_2026_rows_in_model_panels": int(te["date_et"].isin(["2026-11-28", "2026-11-29"]).sum()),
        "historical_calendar_nov_28_29_rows_2023_2025_retained": int(te[te["nfl_season"].isin([2023, 2024, 2025])]["date_et"].str[5:10].isin(["11-28", "11-29"]).sum()),
        "exact_taker_fee": "ceil(0.07*C*P*(1-P)*100)/100, one-contract capital-weighted ROI, DNP excluded on settled F3",
        "bootstrap_B": 2000,
        "bootstrap_clusters": ["gid", "ET date"],
        "multiplicity": ["BH", "Holm"],
    },
    "coverage": {
        "te_rec_clean_rows": int(len(te)),
        "te_rec_rows_by_season": {str(k): int(v) for k, v in te["nfl_season"].value_counts().sort_index().items()},
        "te_rec_source_counts": source_counts,
        "hist_real_vig_rows": int(len(hist)),
        "hist_band_35_65_rows": int(len(hist_band)),
        "hist_band_by_season": {str(k): int(v) for k, v in hist_band["nfl_season"].value_counts().sort_index().items()},
        "hist_band_games": int(hist_band["gid"].nunique()),
        "hist_band_dates": int(hist_band["date_et"].nunique()),
        "hist_band_ask_mean": float(hist_band["ask"].mean()),
        "hist_band_market_p_mean": float(hist_band["market_p"].mean()),
        "hist_band_vig_mean": float(hist_band["vig"].mean()),
        "feature_nonnull_rate_by_season": feature_cov,
    },
    "walk_forward": {
        "folds": fold_summaries,
        "formal_cells": formal_cells,
        "multiplicity": {"n_formal_cells": int(len(formal_cells)),
                         "n_hist_metric_cells": int(sum(c["family"] == "hist_te_rec_b1" for c in formal_cells)),
                         "n_selection_roi_cells": int(sum(c["family"] == "selection_roi_te_rec" for c in formal_cells)),
                         "n_bh_q05": int(np.sum(q_bh <= 0.05)),
                         "n_holm_q05": int(np.sum(q_holm <= 0.05))},
        "primary_variant_selected_oos_rows": int(len(sel_rows)),
    },
    "attd": {
        "market_baseline_available": False,
        "gate_eligible": False,
        "note": "No real ATTD market prices exist in allowed inputs (odds_hist NFL props only rec yds/receptions/rush yds; clean parquet no ATTD; quote_time_log/results 0 KXNFL TE prop/TD series). ATTD is calibration diagnostic vs train base rate only; never a B1_market_close claim.",
        "rows_2023_2025": int(len(attd_hist)),
        "folds": attd_summary,
        "diagnostic_cells": attd_cells,
        "hou_phi_2026_wk16_te": attd_2026_rows,
    },
    "f3": f3_audit,
    "maker_sim": maker_sim,
    "frozen_evaluator": fe_summary,
    "blind_recompute_claims": blind_claims,
    "blind_recompute": blind_summary,
    "artifacts": {
        "script": "research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.py",
        "report": "research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.md",
        "metrics": "research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.json",
        "master_findings_append": "research/freebuff_runs/MASTER_FINDINGS.md",
    },
    "limitations": [
        "ATTD has zero real market prices in allowed local inputs; cannot satisfy the mandatory B1_market_close/real-ask benchmark gate.",
        "F3 NFL TE prop real-ask coverage is only 5 ET dates Dec 24-28 with 1 settled game (HOU_PHI, 8 band+spread rows), not 15+ ET dates; F3 gate cannot certify.",
        "Participation-derived 12-personnel and LB-light rates exist only 2023-2025; 2026 rows carry forward last 2025 team values, and PBP 2026 ends at week 15 (week-16 rows carry last strictly-prior values).",
        "shadow_sim.parquet contains 0 NFL rows; maker simulation and adverse-selection claims cannot be evaluated.",
        "Frozen evaluator p_market was supplied as executable ask for ROI replication; its brier_market field is ask-price Brier, not B1_market_close. Formal B1 comparisons are in walk_forward cells.",
    ],
}

# Provisional JSON needed as --claimed input for blind_recompute.
write_json(result)
try:
    proc = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"),
                           "--preds", TMP_PREDS, "--claimed", OUT_JSON,
                           "--claims-path", "blind_recompute_claims",
                           "--stake", "contract", "--json"],
                          cwd=ROOT, capture_output=True, text=True)
    try:
        br = json.loads(proc.stdout)
    except Exception:
        br = {"result": "PARSE_ERROR", "returncode": proc.returncode,
              "stdout": proc.stdout[-1500:], "stderr": proc.stderr[-1500:]}
    blind_summary = {
        "result": br.get("result"), "returncode": proc.returncode,
        "n_recomputed": br.get("n_recomputed"),
        "split": br.get("split"),
        "comparisons": [{k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                        for c in br.get("comparisons", [])],
        "blocks": br.get("blocks", []), "notes": br.get("notes", []),
    }
finally:
    if os.path.exists(TMP_PREDS):
        os.remove(TMP_PREDS)
result["blind_recompute"] = blind_summary
write_json(result)
log(f"blind_recompute result={blind_summary.get('result')} blocks={blind_summary.get('blocks')}")

# ---------------------------------------------------------------------------
# 8. Markdown report
# ---------------------------------------------------------------------------
def fnum(x, nd=5):
    if x is None:
        return "n/a"
    try:
        if not np.isfinite(float(x)):
            return "n/a"
    except Exception:
        return str(x)
    return f"{float(x):.{nd}f}"
def fci(ci, nd=5):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{fnum(ci[0], nd)}, {fnum(ci[1], nd)}]"
def fpct(x, nd=2):
    if x is None:
        return "n/a"
    return f"{100.0 * float(x):+.{nd}f}%"

L = []
L.append("# FBQ-522: NFL Tight-End Red-Zone Target Share & Seam-Route Mismatch vs Linebacker-Weak Defenses (ATTD + Rec-Yds YES)\n")
L.append(f"**Verdict: {verdict}**  (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; research only, zero live wiring)\n")
L.append("## Pass/Fail Gate\n")
L.append("| Gate | Result | Evidence |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **{hist_b1_beats_f1_f2}** | strict variants {strict_variant_pass}; hist significant cells={len(hist_sig_cells)}/{sum(c['family']=='hist_te_rec_b1' for c in formal_cells)} |")
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable={f3_gate_certifiable}; 0 NFL prop series in quote_time_log; 1 settled 2026 game |")
L.append(f"| ATTD benchmark vs B1/real ask | **Not eligible** | 0 real ATTD market prices in allowed inputs |")
L.append(f"| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched tickers=0 |")
L.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))} |\n")

L.append("## Coverage & Guardrails\n")
L.append(f"- Clean TE receiving-yards rows: {len(te)} (2023={int((te.nfl_season==2023).sum())}, 2024={int((te.nfl_season==2024).sum())}, 2025={int((te.nfl_season==2025).sum())}, 2026 derived Kalshi={int((te.nfl_season==2026).sum())}); real-vig historical rows={len(hist)}, 35-65c band rows={len(hist_band)} across {hist_band['gid'].nunique()} games and {hist_band['date_et'].nunique()} ET dates.")
L.append(f"- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: {result['guards']['translated_columns_present']}).")
L.append(f"- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap (both folds 0). Band mean ask={fnum(hist_band['ask'].mean(),4)}, mean market_p={fnum(hist_band['market_p'].mean(),4)}, mean vig={fnum(hist_band['vig'].mean(),4)}.")
L.append(f"- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B=2000 cluster bootstrap by gid and ET date; BH+Holm over all {len(formal_cells)} formal cells; Nov 28-29 2026 excluded rows in model panels={result['guards']['nov_28_29_2026_rows_in_model_panels']} (historical 2023-2025 calendar Nov 28/29 games retained: {result['guards']['historical_calendar_nov_28_29_rows_2023_2025_retained']}).")
L.append(f"- SQLite opened: none (derived parquet/csv/jsonl only). PBP/participation causal prior EWM (span=8); 2026 week-16 rows use only strictly prior games (PBP 2026 ends week 15; participation 2026 absent, last-2025 team carry-forward).\n")

L.append("## Causal TE Feature Audit (nonnull rate)\n")
L.append("| Feature | 2023 | 2024 | 2025 | 2026 |")
L.append("|---|---|---|---|---|")
for c in NEW_CORE + NEW_CREAT:
    L.append(f"| {c} | " + " | ".join(fnum(feature_cov[str(y)][c], 2) for y in (2023, 2024, 2025, 2026)) + " |")
L.append("")

L.append("## F1/F2 Out-of-Sample vs `B1_market_close` (anchored logistic, C=0.1)\n")
L.append("- `delta = B1 - model`; positive is better. Models: M_PLATT (market logit only), M_CLEAN (clean lags), M_TECORE (+ TE RZ/12p/opp TE allowed), M_FULL (+ creative seam/LB-weak interactions).")
L.append("- Hidden Lock selection: `p_model >= ask + exact taker fee`; ROI is one-contract post-fee capital-weighted.\n")
L.append("| Fold | Variant | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | CI date | q date | dLL gid | q gid | dLL date | q date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for v in VARIANT_ORDER:
        vs = fold_summaries[fold]["variants"][v]
        cb_g = cget("hist_te_rec_b1", fold, v, "brier", "gid")
        cb_d = cget("hist_te_rec_b1", fold, v, "brier", "date_et")
        cl_g = cget("hist_te_rec_b1", fold, v, "logloss", "gid")
        cl_d = cget("hist_te_rec_b1", fold, v, "logloss", "date_et")
        L.append(f"| {fold} | {v} | {vs['n_features']}f / {fold_summaries[fold]['n_test_band_rows']} | {fnum(vs['brier_market'])} | {fnum(vs['brier_model'])} | {fnum(cb_g['effect'])} | {fci(cb_g['ci95'])} | {fnum(cb_g['q_bh'],3)} | {fci(cb_d['ci95'])} | {fnum(cb_d['q_bh'],3)} | {fnum(cl_g['effect'])} | {fnum(cl_g['q_bh'],3)} | {fnum(cl_d['effect'])} | {fnum(cl_d['q_bh'],3)} |")
L.append("")
L.append("### Hidden Lock Selection ROI (post-fee, one contract)\n")
L.append("| Fold | Variant | n sel | hit sel | ROI | CI gid | p gid | q gid | CI date | p date | q date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for v in VARIANT_ORDER:
        csg = cget("selection_roi_te_rec", fold, v, "roi_post_fee_1contract", "gid")
        csd = cget("selection_roi_te_rec", fold, v, "roi_post_fee_1contract", "date_et")
        L.append(f"| {fold} | {v} | {csg['n_selected']} | {fnum(csg['hit_rate_selected'],3)} | {fpct(csg['effect'])} | {fci(csg['ci95'],4)} | {fnum(csg['p_one_sided'],4)} | {fnum(csg['q_bh'],3)} | {fci(csd['ci95'],4)} | {fnum(csd['p_one_sided'],4)} | {fnum(csd['q_bh'],3)} |")
L.append("")
L.append(f"Formal cells: {len(formal_cells)} total ({sum(c['family']=='hist_te_rec_b1' for c in formal_cells)} B1 metric cells + {sum(c['family']=='selection_roi_te_rec' for c in formal_cells)} selection ROI cells); BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}. Strict F1&F2 both-metric/both-cluster BH pass: {hist_b1_beats_f1_f2}.\n")

L.append("## ATTD Diagnostic (No Real Market Baseline Available)\n")
L.append("- No real ATTD market prices exist in allowed inputs: `odds_hist.db` NFL prop markets are only receptions/receiving yards/rush yards; clean parquet has no ATTD; `quote_time_log` NFL series are only KXNFLGAME/SPREAD/TOTAL; `results.jsonl` has 0 NFL rows. ATTD is calibration diagnostic only vs train base rate, not B1/real-ask gate-eligible.\n")
L.append("| Fold | Train->Test | n train | n test | Train TD rate | Test TD rate | Brier base | Brier mod | dBrier | CI gid | q gid | dLL gid | q gid |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    a = attd_summary[fold]
    cg = next((c for c in attd_cells if c["fold"] == fold and c["metric"] == "brier" and c["cluster"] == "gid"), {})
    cl = next((c for c in attd_cells if c["fold"] == fold and c["metric"] == "logloss" and c["cluster"] == "gid"), {})
    L.append(f"| {fold} | {a['train_seasons']}->{a['test_season']} | {a['n_train']} | {a['n_test']} | {fnum(a['train_td_rate'],4)} | {fnum(a['test_td_rate'],4)} | {fnum(a['brier_base_rate'])} | {fnum(a['brier_model'])} | {fnum(a['delta_brier'])} | {fci(cg.get('ci95'))} | {fnum(cg.get('q_bh'),3)} | {fnum(cl.get('effect'))} | {fnum(cl.get('q_bh'),3)} |")
L.append(f"\n2026 week-16 HOU_PHI TE ATTD diagnostic rows: {len(attd_2026_rows)} (no market prices; illustrative only).\n")

L.append("## F3 Dec-2026 Real-Ask Audit & 2026 TE Diagnostic\n")
L.append(f"- Global `quote_time_log`: {f3_audit['quote_time_log']['rows']:,} rows, {f3_audit['quote_time_log']['tickers']:,} tickers, {f3_audit['quote_time_log']['et_dates']} ET dates ({f3_audit['quote_time_log']['n_files']} files); global 15+ dates/23k+ legs gate={f3_audit['global_f3_coverage_gate_15dates_23klegs']}.")
L.append(f"- NFL in `quote_time_log`: only {[r['series'] for r in nfl_series]} ({sum(int(r['rows']) for r in nfl_series):,} rows), NFL prop series={nfl_prop_series}; `results.jsonl`: {n_res:,} rows, {n_res_yesno:,} yes/no, 0 NFL rows.")
L.append(f"- Derived 2026 Kalshi TE receiving-yards real asks: {f3_pricing['te_rec_rows_all_dates']} rows, {f3_pricing['et_dates']} ET dates {f3_pricing['dates_list']}, {f3_pricing['games']} games, pregame_ok={f3_pricing['pregame_ok_rows']}, spread<=0.05 rows={f3_pricing['spread_le_0_05_rows']}, band 35-65c rows={f3_pricing['band_35_65_rows']}, band+spread rows={f3_pricing['band_and_spread_le_0_05_rows']} ({f3_pricing['band_and_spread_games']} games).")
L.append(f"- **F3 certifiable gate=False**: no 15+ ET-date settled NFL TE prop real-ask panel exists. Only HOU_PHI (2026-12-24) is settled: n={f3_settled['n_band_spread_rows']} band+spread rows, DNP dropped={f3_settled['n_dnp_dropped']}, hit={fnum(f3_settled.get('hit_rate'),3)}, Brier mid={fnum(f3_settled.get('brier_mid'))}, Brier model={fnum(f3_settled.get('brier_model'))}, n_selected={f3_settled.get('n_selected')}, ROI selected={fpct(f3_settled.get('roi_post_fee_1contract_selected'))} (diagnostic only, n<10).\n")

L.append("## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)\n")
L.append(f"- `shadow_sim.parquet`: {maker_sim['rows']:,} rows, sport counts {maker_sim['sport_counts']}, NFL rows={maker_sim['nfl_rows']}, matched 2026 TE tickers={maker_sim['matched_2026_te_tickers']}; `slate_dates_total`={maker_sim['slate_dates_total']}. No maker ROI/adverse-selection claim possible; raw `shadow_quotes.db` not opened.\n")

L.append("## Frozen Evaluator & Blind Recompute (Primary OOS Selected Locks)\n")
L.append(f"- `frozen_evaluator.py` on M_FULL pooled F1+F2 selected OOS locks: n={fe_summary.get('n')}, hit_rate={fnum(fe_summary.get('hit_rate'),4)}, brier_model={fnum(fe_summary.get('brier_model'))}, log_loss={fnum(fe_summary.get('log_loss'))}, ece_10bin={fnum(fe_summary.get('ece_10bin'))}, roi_pre_fee={fpct(fe_summary.get('roi_pre_fee'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, cluster95_gid={fci(fe_summary.get('roi_post_fee_boot95_cluster_gid'))}.")
L.append("- Note: frozen evaluator `p_market` was set to executable ask for ROI; its ask-price Brier is not B1_market_close. B1 comparisons are the formal walk-forward cells above.")
L.append(f"- `blind_recompute.py` claims path `blind_recompute_claims`: result=**{blind_summary.get('result')}**, n_recomputed={blind_summary.get('n_recomputed')}, blocks={blind_summary.get('blocks')}, comparisons={[(c.get('metric'), c.get('status')) for c in blind_summary.get('comparisons', [])]}.")
L.append("- Temp OOS prediction parquet deleted after evaluation; no intermediate prediction dumps remain.\n")

L.append("## Limitations\n")
for x in result["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## Artifacts\n")
L.append("- `research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.py`")
L.append("- `research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.json`")
L.append("- `research/freebuff_runs/fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.md`")
L.append("- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.\n")
with open(OUT_MD, "w") as fh:
    fh.write("\n".join(L))
log(f"wrote {OUT_MD}")

# 5-line verified summary (heading + 5 numbered lines), append-only with marker guard.
marker = "## FBQ-522 verified summary"
if os.path.exists(MASTER):
    txt = open(MASTER).read()
    if marker not in txt:
        summ = [
            f"{marker} (2026-12-25)",
            f"1. **FBQ-522 NFL TE red-zone target share & seam-route mismatch vs LB-weak defenses (ATTD + Rec-Yds YES): verdict={verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}; B=2000 gid/ET-date cluster bootstrap; strict F1&F2 B1 beat={hist_b1_beats_f1_f2}).",
            f"2. **Coverage/guardrails:** real-vig historical TE rec rows={len(te[te.nfl_season.isin([2023,2024,2025])])} (model panel vig<=0.05={len(hist)}, band 35-65c={len(hist_band)}, {hist_band['gid'].nunique()} games/{hist_band['date_et'].nunique()} dates); F1 2023->2024 and F2 2023-24->2025 zero gid overlap; translated_main_fair used=0; ET dates, exact ceil taker fees, DNP excluded; SQLite opened=none; PBP/participation causal priors (span=8) with strict prior-date 2026 fill.",
            f"3. **F1/F2 OOS vs B1_market_close:** hist_score_pass={hist_b1_beats_f1_f2}; best Brier delta cell={max([c for c in formal_cells if c['family']=='hist_te_rec_b1' and c['metric']=='brier'], key=lambda c: c['effect'] if c['effect'] is not None else -9)['effect']:+.5f} ({max([c for c in formal_cells if c['family']=='hist_te_rec_b1' and c['metric']=='brier'], key=lambda c: c['effect'] if c['effect'] is not None else -9)['fold']}|{max([c for c in formal_cells if c['family']=='hist_te_rec_b1' and c['metric']=='brier'], key=lambda c: c['effect'] if c['effect'] is not None else -9)['variant']}|{max([c for c in formal_cells if c['family']=='hist_te_rec_b1' and c['metric']=='brier'], key=lambda c: c['effect'] if c['effect'] is not None else -9)['cluster']}, q={max([c for c in formal_cells if c['family']=='hist_te_rec_b1' and c['metric']=='brier'], key=lambda c: c['effect'] if c['effect'] is not None else -9)['q_bh']:.3f}); M_FULL selected OOS locks n={len(sel_rows)}, post-fee ROI={fpct(fe_summary.get('roi_post_fee'))}.",
            f"4. **F3 Dec-2026 & ATTD/maker:** global quote_time_log={f3_audit['quote_time_log']['tickers']:,} tickers/{f3_audit['quote_time_log']['et_dates']} ET dates, results={n_res:,} rows, but 0 NFL prop series/0 NFL results; derived 2026 Kalshi TE rec={f3_pricing['te_rec_rows_all_dates']} rows/{f3_pricing['et_dates']} ET dates (band+spread={f3_pricing['band_and_spread_le_0_05_rows']}), 1 settled HOU_PHI game n={f3_settled['n_band_spread_rows']} -> F3 gate=False; ATTD market benchmark unavailable (0 real ATTD prices, diagnostic only); shadow_sim NFL rows=0 matched=0 -> no maker claim.",
            f"5. **Artifacts/guardrails:** `fbq522_nfl_te_redzone_seam_mismatch_attd_rec_yds_yes.py`, `.json`, `.md`; frozen_evaluator ran (selected OOS n={fe_summary.get('n')}, brier_model={fnum(fe_summary.get('brier_model'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}); blind_recompute={blind_summary.get('result')}; temp prediction dumps deleted; research only, zero live wiring/API/secrets/bets/git commit/push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n" + "\n".join(summ) + "\n")
        log("appended 5-line FBQ-522 summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already has FBQ-522 marker; skipped append")
log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD}")
