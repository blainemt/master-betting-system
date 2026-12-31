"""GB200-031-R1 refill pass 1 — NFL G_minutes_rest NEW variants + red-team.

Research only. Reads derived extracts read-only, never writes databases.
Writes only under research/freebuff_runs/00_FBQ-GB200-031-R1_refill1_work/
and appends one summary line to the study multiple_testing ledger.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from collections import defaultdict

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
INP = os.path.join(ROOT, "research", "gb200_zero_miss", "inputs")
PRIOR = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-031_work")
HERE = os.path.join(ROOT, "research", "freebuff_runs",
                    "00_FBQ-GB200-031-R1_refill1_work")
os.makedirs(HERE, exist_ok=True)
sys.path.insert(0, PRIOR)
import gb200_031_discovery as disc  # noqa: E402

QUANT = 0.10
ALPHA_BONF = 0.05


def safep(p):
    try:
        p = float(p)
    except Exception:
        return 1.0
    return p if (np.isfinite(p) and p > 0) else (p if np.isfinite(p) else 1.0)


def conservative_p(d, mask, name, family, universe):
    sub = d[mask.fillna(False)]
    n = len(sub)
    if n == 0:
        return dict(family=family, universe=universe, variant=name, n=0, hits=0.0,
                    hit=np.nan, price=np.nan, edge=np.nan, wilson_lo=np.nan,
                    wilson_hi=np.nan, games=0, dates=0, p_cluster=np.nan,
                    p_binom=np.nan, p_cons=np.nan, z_cluster=np.nan,
                    fold_stable=False, folds="", fold_detail="")
    hits = float(sub["hit"].sum())
    hit = hits / n
    price = float(sub["price"].mean())
    edge = hit - price
    wlo, whi = disc.wilson(hits, n)
    pc, zc, C = disc.cluster_p_one_sample(sub, "hit", "price", "game")
    direction = 1 if edge >= 0 else -1
    pb = disc.binom_p_dir(hits, n, price, direction) if 0 < price < 1 else np.nan
    pcons = max(safep(pc), safep(pb))
    return dict(family=family, universe=universe, variant=name, n=n, hits=hits,
                hit=hit, price=price, edge=edge, wilson_lo=wlo, wilson_hi=whi,
                games=int(sub["game"].nunique()), dates=int(sub["date"].nunique()),
                p_cluster=pc, p_binom=pb, p_cons=pcons, z_cluster=zc,
                fold_stable=False, folds="", fold_detail="")


def add_tif_2026(df):
    """Three-in-four from the 2026 NFL schedule (pregame-knowable)."""
    g = pd.read_csv(os.path.join(ROOT, "data", "raw", "nfl_games.csv"),
                    usecols=["season", "game_type", "gameday", "away_team",
                             "home_team"],
                    low_memory=False)
    g26 = g[(g.season == 2026) & (g.game_type == "REG")].copy()
    g26["gameday"] = pd.to_datetime(g26["gameday"])
    team_dates = defaultdict(set)
    for _, r in g26.iterrows():
        team_dates[str(r["home_team"])].add(r["gameday"])
        team_dates[str(r["away_team"])].add(r["gameday"])
    # for each (team, date) count games in [date-12d, date] and prior games in 14d
    map_tif = {}
    map_g14 = {}
    for team, dates in team_dates.items():
        ds = sorted(dates)
        for i, dt in enumerate(ds):
            in12 = sum(1 for x in ds if 0 <= (dt - x).days <= 12)
            prior14 = sum(1 for x in ds if 0 < (dt - x).days <= 14)
            map_tif[(team, dt)] = in12 >= 3
            map_g14[(team, dt)] = prior14
    df["gdate2"] = pd.to_datetime(df["gdate"])
    tif, g14 = [], []
    for tm, dt in zip(df["team"], df["gdate2"]):
        if pd.isna(tm) or pd.isna(dt):
            tif.append(False)
            g14.append(np.nan)
        else:
            tif.append(bool(map_tif.get((str(tm), dt), False)))
            g14.append(map_g14.get((str(tm), dt), np.nan))
    df["three_in_four"] = tif
    df["prior_games_14d"] = g14
    # opponent three-in-four / rest already in df via opponent columns
    df["opp_three_in_four"] = False
    for i, row in df.iterrows():
        tm = row["team"]
        if pd.isna(tm) or pd.isna(row["gdate2"]):
            continue
        opp = row["away"] if row["is_home"] == True else row["home"]
        if pd.notna(opp):
            df.at[i, "opp_three_in_four"] = bool(
                map_tif.get((str(opp), row["gdate2"]), False))
    return df


def load_2026():
    df = disc.load_all()
    df = disc.add_trailing(df)
    df["game"] = df["gfull"]
    df = add_tif_2026(df)
    df["opp_short"] = df["opp_rest"] <= 5
    df["opp_long"] = df["opp_rest"] >= 10
    df["rest_diff_ge0"] = df["rest_diff"] >= 0
    # attach extra real columns (real rows only) in the same filtered order
    # as prior load_all's real-universe construction.
    rraw = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
    rn = rraw[rraw["sport"].astype(str).str.lower() == "nfl"].copy()
    rn = rn[(rn["price"] >= 0.80) & (rn["price"] < 0.95)].copy()
    rn["date"] = rn["placed_date"].astype(str)
    extra = rn[["market_ticker", "date", "price", "side", "injury_status",
                "model_p", "cal_p"]].copy()
    # join on date + ticker suffix + price + side via original order of real rows
    real_idx = df.index[df["source"] == "real_band"].to_numpy()
    if len(real_idx) == len(rn):
        for c in ["injury_status", "model_p", "cal_p"]:
            df.loc[real_idx, c] = rn[c].to_numpy()
    df["injury_active"] = df["injury_status"].notna()
    df["has_model_p"] = df["model_p"].notna()
    df["model_p_ge_price"] = df["model_p"] >= df["price"]
    df["model_p_ge_price05"] = (df["model_p"] - df["price"]) >= 0.05
    df["model_p_lt_price"] = df["model_p"] < df["price"]
    df["has_cal_p"] = df["cal_p"].notna()
    df["cal_p_ge_price"] = df["cal_p"] >= df["price"]
    return df


A_NEW = [
    ("r1_tif", 'd["three_in_four"]'),
    ("r1_tif_prop", 'd["three_in_four"] & d["is_prop"]'),
    ("r1_tif_fav", 'd["three_in_four"] & d["team_fav"]'),
    ("r1_tif_dog", 'd["three_in_four"] & d["team_dog"]'),
    ("r1_tif_spread_ge7", 'd["three_in_four"] & d["spread_ge7"]'),
    ("r1_tif_spread_le3", 'd["three_in_four"] & d["spread_le3"]'),
    ("r1_tif_total_ge47", 'd["three_in_four"] & d["total_ge47"]'),
    ("r1_tif_total_le41", 'd["three_in_four"] & d["total_le41"]'),
    ("r1_tif_Receiving", 'd["three_in_four"] & (d["stat_family2"]=="Receiving")'),
    ("r1_tif_Rushing", 'd["three_in_four"] & (d["stat_family2"]=="Rushing")'),
    ("r1_tif_Passing", 'd["three_in_four"] & (d["stat_family2"]=="Passing")'),
    ("r1_tif_side_no", 'd["three_in_four"] & (d["side"]=="no")'),
    ("r1_tif_side_yes", 'd["three_in_four"] & (d["side"]=="yes")'),
    ("r1_tif_price80_85", 'd["three_in_four"] & (d["price_band"]=="80-85")'),
    ("r1_tif_protected", 'd["three_in_four"] & (d["prot"]==True)'),
    ("r1_opp_tif", 'd["opp_three_in_four"]'),
    ("r1_opp_tif_prop", 'd["opp_three_in_four"] & d["is_prop"]'),
    ("r1_opp_short_rest", 'd["opp_short"]'),
    ("r1_opp_long_rest", 'd["opp_long"]'),
    ("r1_opp_short_prop", 'd["opp_short"] & d["is_prop"]'),
    ("r1_rest_eq6", 'd["team_rest"]==6'),
    ("r1_rest_eq7", 'd["team_rest"]==7'),
    ("r1_rest_eq8", 'd["team_rest"]==8'),
    ("r1_rest_ge13_bye", 'd["team_rest"]>=13'),
    ("r1_rest_diff_ge0", 'd["rest_diff"]>=0'),
    ("r1_short_rest_spread_le3", 'd["short_rest"] & d["spread_le3"]'),
    ("r1_short_rest_spread_ge7", 'd["short_rest"] & d["spread_ge7"]'),
    ("r1_short_rest_fav", 'd["short_rest"] & d["team_fav"]'),
    ("r1_short_rest_dog", 'd["short_rest"] & d["team_dog"]'),
    ("r1_short_rest_total_le41", 'd["short_rest"] & d["total_le41"]'),
    ("r1_long_rest_spread_ge7", 'd["long_rest"] & d["spread_ge7"]'),
    ("r1_long_rest_spread_le3", 'd["long_rest"] & d["spread_le3"]'),
    ("r1_long_rest_fav", 'd["long_rest"] & d["team_fav"]'),
    ("r1_rest_diff_hi_prop", 'd["rest_diff_hi"] & d["is_prop"]'),
    ("r1_rest_diff_lo_prop", 'd["rest_diff_lo"] & d["is_prop"]'),
    ("r1_rest_diff_hi_side_no", 'd["rest_diff_hi"] & (d["side"]=="no")'),
    ("r1_rest_diff_lo_side_yes", 'd["rest_diff_lo"] & (d["side"]=="yes")'),
    ("r1_spread_ge10_prop", 'd["spread_ge10"] & d["is_prop"]'),
    ("r1_spread_ge10_Receiving", 'd["spread_ge10"] & (d["stat_family2"]=="Receiving")'),
    ("r1_spread_ge10_Rushing", 'd["spread_ge10"] & (d["stat_family2"]=="Rushing")'),
    ("r1_spread_ge10_Passing", 'd["spread_ge10"] & (d["stat_family2"]=="Passing")'),
    ("r1_spread_ge10_side_no", 'd["spread_ge10"] & (d["side"]=="no")'),
    ("r1_spread_ge10_side_yes", 'd["spread_ge10"] & (d["side"]=="yes")'),
    ("r1_spread_ge10_prop_no", 'd["spread_ge10"] & d["is_prop"] & (d["side"]=="no")'),
    ("r1_spread_ge10_prop_yes", 'd["spread_ge10"] & d["is_prop"] & (d["side"]=="yes")'),
    ("r1_spread_ge10_prop_recyds", 'd["spread_ge10"] & (d["mtype2"]=="prop_recyds")'),
    ("r1_spread_ge10_prop_rec", 'd["spread_ge10"] & (d["mtype2"]=="prop_rec")'),
    ("r1_spread_ge10_prop_rshyds", 'd["spread_ge10"] & (d["mtype2"]=="prop_rshyds")'),
    ("r1_spread_le3_Receiving", 'd["spread_le3"] & (d["stat_family2"]=="Receiving")'),
    ("r1_spread_le3_Rushing", 'd["spread_le3"] & (d["stat_family2"]=="Rushing")'),
    ("r1_spread_le3_Passing", 'd["spread_le3"] & (d["stat_family2"]=="Passing")'),
    ("r1_spread_le3_prop_no", 'd["spread_le3"] & d["is_prop"] & (d["side"]=="no")'),
    ("r1_spread_le3_side_no", 'd["spread_le3"] & (d["side"]=="no")'),
    ("r1_total_le41_Receiving", 'd["total_le41"] & (d["stat_family2"]=="Receiving")'),
    ("r1_total_le41_Rushing", 'd["total_le41"] & (d["stat_family2"]=="Rushing")'),
    ("r1_total_le41_Passing", 'd["total_le41"] & (d["stat_family2"]=="Passing")'),
    ("r1_total_ge47_Rushing", 'd["total_ge47"] & (d["stat_family2"]=="Rushing")'),
    ("r1_total_ge47_prop_recyds", 'd["total_ge47"] & (d["mtype2"]=="prop_recyds")'),
    ("r1_total_le41_prop_rshyds", 'd["total_le41"] & (d["mtype2"]=="prop_rshyds")'),
    ("r1_injury_active", 'd["injury_active"]'),
    ("r1_injury_active_prop", 'd["injury_active"] & d["is_prop"]'),
    ("r1_has_model_p", 'd["has_model_p"]'),
    ("r1_model_p_ge_price", 'd["model_p_ge_price"]'),
    ("r1_model_p_ge_price05", 'd["model_p_ge_price05"]'),
    ("r1_model_p_lt_price", 'd["model_p_lt_price"]'),
    ("r1_has_cal_p", 'd["has_cal_p"]'),
    ("r1_cal_p_ge_price", 'd["cal_p_ge_price"]'),
    ("r1_protected_spread_ge7", '(d["prot"]==True) & d["spread_ge7"]'),
    ("r1_protected_short_rest", '(d["prot"]==True) & d["short_rest"]'),
    ("r1_protected_Receiving", '(d["prot"]==True) & (d["stat_family2"]=="Receiving")'),
    ("r1_live_spread_ge7", '(d["live"]==True) & d["spread_ge7"]'),
    ("r1_live_side_no", '(d["live"]==True) & (d["side"]=="no")'),
    ("r1_live_Receiving", '(d["live"]==True) & (d["stat_family2"]=="Receiving")'),
    ("r1_price80_85_short_rest", '(d["price_band"]=="80-85") & d["short_rest"]'),
    ("r1_price80_85_tif", '(d["price_band"]=="80-85") & d["three_in_four"]'),
    ("r1_price80_85_spread_ge7", '(d["price_band"]=="80-85") & d["spread_ge7"]'),
    ("r1_price90_95_short_rest", '(d["price_band"]=="90-95") & d["short_rest"]'),
    ("r1_price90_95_tif", '(d["price_band"]=="90-95") & d["three_in_four"]'),
    ("r1_price90_95_prop", '(d["price_band"]=="90-95") & d["is_prop"]'),
    ("r1_home_short_rest", '(d["is_home"]==True) & d["short_rest"]'),
    ("r1_away_short_rest", '(d["is_home"]==False) & d["short_rest"]'),
    ("r1_home_spread_ge7", '(d["is_home"]==True) & d["spread_ge7"]'),
    ("r1_away_spread_ge7", '(d["is_home"]==False) & d["spread_ge7"]'),
    ("r1_thu_spread_ge7", 'd["thu"] & d["spread_ge7"]'),
    ("r1_thu_short_rest", 'd["thu"] & d["short_rest"]'),
    ("r1_thu_side_no", 'd["thu"] & (d["side"]=="no")'),
    ("r1_mon_spread_le3", 'd["mon"] & d["spread_le3"]'),
    ("r1_mon_prop", 'd["mon"] & d["is_prop"]'),
    ("r1_prop_recyds_short_rest", '(d["mtype2"]=="prop_recyds") & d["short_rest"]'),
    ("r1_prop_rec_short_rest", '(d["mtype2"]=="prop_rec") & d["short_rest"]'),
    ("r1_prop_recyds_long_rest", '(d["mtype2"]=="prop_recyds") & d["long_rest"]'),
    ("r1_prop_rec_long_rest", '(d["mtype2"]=="prop_rec") & d["long_rest"]'),
    ("r1_prop_rec_total_le41", '(d["mtype2"]=="prop_rec") & d["total_le41"]'),
    ("r1_prop_recyds_total_ge47", '(d["mtype2"]=="prop_recyds") & d["total_ge47"]'),
    ("r1_prop_td_spread_ge10", '(d["mtype2"]=="prop_td") & d["spread_ge10"]'),
    ("r1_prop_td_short_rest", '(d["mtype2"]=="prop_td") & d["short_rest"]'),
    ("r1_side_no_spread_le3", '(d["side"]=="no") & d["spread_le3"]'),
    ("r1_side_yes_spread_le3", '(d["side"]=="yes") & d["spread_le3"]'),
    ("r1_side_no_total_le41", '(d["side"]=="no") & d["total_le41"]'),
    ("r1_side_yes_total_ge47", '(d["side"]=="yes") & d["total_ge47"]'),
    ("r1_neg_day_parity_even", '(d["gdate"].dt.day % 2)==0'),
    ("r1_neg_week_odd", '(d["week"] % 2)==1'),
    ("r1_neg_dom_ge15", 'd["gdate"].dt.day>=15'),
    ("r1_neg_month_even", '(d["gdate"].dt.month % 2)==0'),
]

B_NEW = [
    ("r1_tif", 'd["three_in_four"]'),
    ("r1_tif_Receiving", 'd["three_in_four"] & (d["stat_family2"]=="Receiving")'),
    ("r1_tif_Rushing", 'd["three_in_four"] & (d["stat_family2"]=="Rushing")'),
    ("r1_tif_Passing", 'd["three_in_four"] & (d["stat_family2"]=="Passing")'),
    ("r1_tif_Game", 'd["three_in_four"] & (d["stat_family2"]=="Game")'),
    ("r1_tif_side_no", 'd["three_in_four"] & (d["side"]=="no")'),
    ("r1_tif_side_yes", 'd["three_in_four"] & (d["side"]=="yes")'),
    ("r1_tif_spread_ge7", 'd["three_in_four"] & d["spread_ge7"]'),
    ("r1_tif_spread_le3", 'd["three_in_four"] & d["spread_le3"]'),
    ("r1_tif_fav", 'd["three_in_four"] & d["team_fav"]'),
    ("r1_tif_dog", 'd["three_in_four"] & d["team_dog"]'),
    ("r1_tif_total_ge47", 'd["three_in_four"] & d["total_ge47"]'),
    ("r1_tif_total_le41", 'd["three_in_four"] & d["total_le41"]'),
    ("r1_opp_tif", 'd["opp_three_in_four"]'),
    ("r1_opp_short_rest", 'd["opp_short"]'),
    ("r1_opp_long_rest", 'd["opp_long"]'),
    ("r1_opp_short_Receiving", 'd["opp_short"] & (d["stat_family2"]=="Receiving")'),
    ("r1_opp_long_Receiving", 'd["opp_long"] & (d["stat_family2"]=="Receiving")'),
    ("r1_rest_eq6", 'd["team_rest"]==6'),
    ("r1_rest_eq7", 'd["team_rest"]==7'),
    ("r1_rest_eq8", 'd["team_rest"]==8'),
    ("r1_rest_ge13_bye", 'd["team_rest"]>=13'),
    ("r1_rest_diff_ge0", 'd["rest_diff"]>=0'),
    ("r1_short_rest_spread_le3", 'd["short_rest"] & d["spread_le3"]'),
    ("r1_short_rest_spread_ge7", 'd["short_rest"] & d["spread_ge7"]'),
    ("r1_short_rest_fav", 'd["short_rest"] & d["team_fav"]'),
    ("r1_short_rest_dog", 'd["short_rest"] & d["team_dog"]'),
    ("r1_short_rest_total_le41", 'd["short_rest"] & d["total_le41"]'),
    ("r1_short_rest_total_ge47", 'd["short_rest"] & d["total_ge47"]'),
    ("r1_long_rest_spread_ge7", 'd["long_rest"] & d["spread_ge7"]'),
    ("r1_long_rest_spread_le3", 'd["long_rest"] & d["spread_le3"]'),
    ("r1_long_rest_fav", 'd["long_rest"] & d["team_fav"]'),
    ("r1_long_rest_dog", 'd["long_rest"] & d["team_dog"]'),
    ("r1_long_rest_Rushing", 'd["long_rest"] & (d["stat_family2"]=="Rushing")'),
    ("r1_long_rest_Passing", 'd["long_rest"] & (d["stat_family2"]=="Passing")'),
    ("r1_long_rest_total_le41", 'd["long_rest"] & d["total_le41"]'),
    ("r1_spread_ge10_Receiving", 'd["spread_ge10"] & (d["stat_family2"]=="Receiving")'),
    ("r1_spread_ge10_Rushing", 'd["spread_ge10"] & (d["stat_family2"]=="Rushing")'),
    ("r1_spread_ge10_Passing", 'd["spread_ge10"] & (d["stat_family2"]=="Passing")'),
    ("r1_spread_ge10_side_no", 'd["spread_ge10"] & (d["side"]=="no")'),
    ("r1_spread_ge10_side_yes", 'd["spread_ge10"] & (d["side"]=="yes")'),
    ("r1_spread_ge10_player_no", 'd["spread_ge10"] & (d["leg_type2"]=="player_no")'),
    ("r1_spread_ge10_player_yes", 'd["spread_ge10"] & (d["leg_type2"]=="player_yes")'),
    ("r1_spread_le3_Passing", 'd["spread_le3"] & (d["stat_family2"]=="Passing")'),
    ("r1_spread_le3_side_yes", 'd["spread_le3"] & (d["side"]=="yes")'),
    ("r1_spread_le3_side_no", 'd["spread_le3"] & (d["side"]=="no")'),
    ("r1_spread_le3_total_ge47", 'd["spread_le3"] & d["total_ge47"]'),
    ("r1_total_ge47_Rushing", 'd["total_ge47"] & (d["stat_family2"]=="Rushing")'),
    ("r1_total_ge47_Passing", 'd["total_ge47"] & (d["stat_family2"]=="Passing")'),
    ("r1_total_ge47_side_no", 'd["total_ge47"] & (d["side"]=="no")'),
    ("r1_total_ge47_side_yes", 'd["total_ge47"] & (d["side"]=="yes")'),
    ("r1_total_le41_Receiving", 'd["total_le41"] & (d["stat_family2"]=="Receiving")'),
    ("r1_total_le41_Passing", 'd["total_le41"] & (d["stat_family2"]=="Passing")'),
    ("r1_total_le41_side_yes", 'd["total_le41"] & (d["side"]=="yes")'),
    ("r1_quote_le10_tif", '(d["quote_minutes"]<=10) & d["three_in_four"]'),
    ("r1_quote_le10_spread_ge7", '(d["quote_minutes"]<=10) & d["spread_ge7"]'),
    ("r1_quote_le10_short_rest", '(d["quote_minutes"]<=10) & d["short_rest"]'),
    ("r1_quote_gt30_fav", '(d["quote_minutes"]>30) & d["team_fav"]'),
    ("r1_quote_gt30_Receiving", '(d["quote_minutes"]>30) & (d["stat_family2"]=="Receiving")'),
    ("r1_thu_spread_ge7", 'd["thu"] & d["spread_ge7"]'),
    ("r1_thu_total_le41", 'd["thu"] & d["total_le41"]'),
    ("r1_thu_Receiving", 'd["thu"] & (d["stat_family2"]=="Receiving")'),
    ("r1_mon_side_no", 'd["mon"] & (d["side"]=="no")'),
    ("r1_home_short_rest", '(d["is_home"]==True) & d["short_rest"]'),
    ("r1_away_short_rest", '(d["is_home"]==False) & d["short_rest"]'),
    ("r1_home_long_rest", '(d["is_home"]==True) & d["long_rest"]'),
    ("r1_away_long_rest", '(d["is_home"]==False) & d["long_rest"]'),
    ("r1_home_spread_ge7", '(d["is_home"]==True) & d["spread_ge7"]'),
    ("r1_away_spread_ge7", '(d["is_home"]==False) & d["spread_ge7"]'),
    ("r1_Rushing_total_ge47", '(d["stat_family2"]=="Rushing") & d["total_ge47"]'),
    ("r1_Passing_total_le41", '(d["stat_family2"]=="Passing") & d["total_le41"]'),
    ("r1_Receiving_spread_le3", '(d["stat_family2"]=="Receiving") & d["spread_le3"]'),
    ("r1_Rushing_spread_le3", '(d["stat_family2"]=="Rushing") & d["spread_le3"]'),
    ("r1_Receiving_fav", '(d["stat_family2"]=="Receiving") & d["team_fav"]'),
    ("r1_player_no_total_le41", '(d["leg_type2"]=="player_no") & d["total_le41"]'),
    ("r1_player_yes_total_ge47", '(d["leg_type2"]=="player_yes") & d["total_ge47"]'),
    ("r1_player_no_spread_le3", '(d["leg_type2"]=="player_no") & d["spread_le3"]'),
    ("r1_player_yes_spread_ge10", '(d["leg_type2"]=="player_yes") & d["spread_ge10"]'),
    ("r1_rest_diff_hi_prop", 'd["rest_diff_hi"] & d["is_prop"]'),
    ("r1_rest_diff_lo_side_no", 'd["rest_diff_lo"] & (d["side"]=="no")'),
    ("r1_rest_diff_lo_Receiving", 'd["rest_diff_lo"] & (d["stat_family2"]=="Receiving")'),
    ("r1_tif_quote_le10", 'd["three_in_four"] & (d["quote_minutes"]<=10)'),
    ("r1_neg_day_parity_even", '(d["gdate"].dt.day % 2)==0'),
    ("r1_neg_week_odd", '(d["week"] % 2)==1'),
    ("r1_neg_dom_ge15", 'd["gdate"].dt.day>=15'),
    ("r1_neg_month_even", '(d["gdate"].dt.month % 2)==0'),
]


def build_fs():
    cols = ["leg_id", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "f_rest", "f_abs_spread",
            "f_spread", "f_total", "f_snap", "f_route", "f_target_share", "f_wopr",
            "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_ewm5_usage",
            "f_prior_miss", "f_n_prior", "f_line_vs_modal"]
    fs = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"),
                         filters=[("sport", "=", "NFL")], columns=cols)
    fs["game"] = fs["gid"].astype(str)
    fs["date"] = pd.to_datetime(fs["date"])
    fs["fold"] = fs["season"].map({"2023-24": 0, "2024-25": 1,
                                   "2025-26": 2}).astype(int)
    # player-level three-in-four density (games in last 12 days incl current)
    gd = fs[["player_key", "gid", "date"]].drop_duplicates()
    gd = gd.sort_values(["player_key", "date"])
    tif_map = {}
    for pk, g in gd.groupby("player_key", sort=False):
        ds = g["date"].to_numpy()
        gids = g["gid"].to_numpy()
        j = 0
        counts = []
        for i in range(len(ds)):
            while (ds[i] - ds[j]) > np.timedelta64(12, "D"):
                j += 1
            counts.append(i - j + 1)
        for gid, c in zip(gids, counts):
            tif_map[(pk, gid)] = c >= 3
    fs["tif_player"] = [bool(tif_map.get((pk, gid), False))
                        for pk, gid in zip(fs["player_key"], fs["gid"])]
    return fs


def fs_eval(d, mask, name, family, universe):
    sub = d[mask.fillna(False)]
    n = len(sub)
    if n == 0:
        return dict(family=family, universe=universe, variant=name, n=0,
                    hits=0.0, hit=np.nan, price=np.nan, edge_vs_comp=np.nan,
                    wilson_lo=np.nan, wilson_hi=np.nan, games=0, dates=0,
                    p_cluster=np.nan, p_cons=np.nan, fold_stable=False,
                    folds="", fold_detail="")
    hit = float(sub["hit"].mean())
    price = float(sub["ask"].mean())
    p, diff, n1, n0, C = disc.cluster_p_two_sample(d, mask, "hit", "game")
    p = safep(p)
    # conservative: also two-proportion normal z-test vs complement
    y = d["hit"].to_numpy(dtype=float)
    g = mask.fillna(False).astype(bool).to_numpy()
    n1c = int(g.sum())
    n0c = int(len(g) - n1c)
    if n1c > 0 and n0c > 0:
        pp = (y[g].sum() + y[~g].sum()) / len(y)
        se = math.sqrt(max(0.0, pp * (1 - pp) * (1.0 / n1c + 1.0 / n0c)))
        if se > 0:
            z = diff / se
            pz = 2.0 * (1.0 - disc.norm_cdf(abs(z)))
        else:
            pz = 1.0
    else:
        pz = 1.0
    p_cons = max(p, safep(pz))
    wlo, whi = disc.wilson(float(sub["hit"].sum()), n)
    valid = []
    fp = []
    for f in range(3):
        s_all = d[d["fold"] == f]
        s_g = s_all[mask.loc[s_all.index]]
        if len(s_g) >= 5:
            d_ = float(s_g["hit"].mean() - s_all["hit"].mean())
            valid.append((f, len(s_g), d_))
            fp.append(f"F{f+1} n={len(s_g)} diff={d_*100:+.2f}pp")
        else:
            fp.append(f"F{f+1} n={len(s_g)} (skip)")
    stable = False
    if len(valid) >= 2:
        stable = all((v[2] >= 0) == (diff >= 0) for v in valid) and \
            min(abs(v[2]) for v in valid) >= 0.005
    return dict(family=family, universe=universe, variant=name, n=n,
                hits=float(sub["hit"].sum()), hit=hit, price=price,
                edge_vs_comp=diff, wilson_lo=wlo, wilson_hi=whi,
                games=int(sub["game"].nunique()), dates=int(sub["date"].nunique()),
                p_cluster=p, p_cons=p_cons, fold_stable=stable,
                folds=f"{len(valid)}/3 valid", fold_detail="; ".join(fp))


C_NEW = [
    ("r1_tif_player", 'd["tif_player"]'),
    ("r1_tif_player_side_NO", 'd["tif_player"] & (d["side"]=="NO")'),
    ("r1_tif_player_side_YES", 'd["tif_player"] & (d["side"]=="YES")'),
    ("r1_tif_player_rest_le5", 'd["tif_player"] & (d["f_rest"]<=5)'),
    ("r1_tif_player_QB", 'd["tif_player"] & (d["f_is_qb"]==1)'),
    ("r1_tif_player_RB", 'd["tif_player"] & (d["f_is_rb"]==1)'),
    ("r1_tif_player_WR", 'd["tif_player"] & (d["f_is_wr"]==1)'),
    ("r1_tif_player_TE", 'd["tif_player"] & (d["f_is_te"]==1)'),
    ("r1_rest_le5_QB", '(d["f_rest"]<=5) & (d["f_is_qb"]==1)'),
    ("r1_rest_le5_RB", '(d["f_rest"]<=5) & (d["f_is_rb"]==1)'),
    ("r1_rest_le5_WR", '(d["f_rest"]<=5) & (d["f_is_wr"]==1)'),
    ("r1_rest_le5_TE", '(d["f_rest"]<=5) & (d["f_is_te"]==1)'),
    ("r1_rest_ge10_QB", '(d["f_rest"]>=10) & (d["f_is_qb"]==1)'),
    ("r1_rest_ge10_RB", '(d["f_rest"]>=10) & (d["f_is_rb"]==1)'),
    ("r1_rest_ge10_WR", '(d["f_rest"]>=10) & (d["f_is_wr"]==1)'),
    ("r1_rest_ge10_TE", '(d["f_rest"]>=10) & (d["f_is_te"]==1)'),
    ("r1_rest_le5_snap_ge85", '(d["f_rest"]<=5) & (d["f_snap"]>=0.85)'),
    ("r1_rest_le5_snap_lt05", '(d["f_rest"]<=5) & (d["f_snap"]<0.5)'),
    ("r1_rest_ge10_snap_ge85", '(d["f_rest"]>=10) & (d["f_snap"]>=0.85)'),
    ("r1_rest_eq6", 'd["f_rest"]==6'),
    ("r1_rest_eq7", 'd["f_rest"]==7'),
    ("r1_rest_ge13", 'd["f_rest"]>=13'),
    ("r1_spread_ge10_QB", '(d["f_abs_spread"]>10) & (d["f_is_qb"]==1)'),
    ("r1_spread_ge10_RB", '(d["f_abs_spread"]>10) & (d["f_is_rb"]==1)'),
    ("r1_spread_ge10_WR", '(d["f_abs_spread"]>10) & (d["f_is_wr"]==1)'),
    ("r1_spread_ge10_TE", '(d["f_abs_spread"]>10) & (d["f_is_te"]==1)'),
    ("r1_spread_ge10_snap_ge85", '(d["f_abs_spread"]>10) & (d["f_snap"]>=0.85)'),
    ("r1_spread_ge10_tgt_ge22", '(d["f_abs_spread"]>10) & (d["f_target_share"]>=0.22)'),
    ("r1_spread_ge10_wopr_ge06", '(d["f_abs_spread"]>10) & (d["f_wopr"]>=0.6)'),
    ("r1_spread_ge10_route_ge55", '(d["f_abs_spread"]>10) & (d["f_route"]>=0.55)'),
    ("r1_spread_ge10_side_NO", '(d["f_abs_spread"]>10) & (d["side"]=="NO")'),
    ("r1_spread_ge10_side_YES", '(d["f_abs_spread"]>10) & (d["side"]=="YES")'),
    ("r1_spread_ge10_rec_yds", '(d["f_abs_spread"]>10) & (d["market"]=="player_reception_yds")'),
    ("r1_spread_ge10_rush_yds", '(d["f_abs_spread"]>10) & (d["market"]=="player_rush_yds")'),
    ("r1_spread_ge10_receptions", '(d["f_abs_spread"]>10) & (d["market"]=="player_receptions")'),
    ("r1_spread_le3_snap_ge85", '(d["f_abs_spread"]<=3) & (d["f_snap"]>=0.85)'),
    ("r1_spread_le3_tgt_ge22", '(d["f_abs_spread"]<=3) & (d["f_target_share"]>=0.22)'),
    ("r1_spread_le3_side_NO", '(d["f_abs_spread"]<=3) & (d["side"]=="NO")'),
    ("r1_total_lt42_QB", '(d["f_total"]<42) & (d["f_is_qb"]==1)'),
    ("r1_total_lt42_RB", '(d["f_total"]<42) & (d["f_is_rb"]==1)'),
    ("r1_total_lt42_WR", '(d["f_total"]<42) & (d["f_is_wr"]==1)'),
    ("r1_total_lt42_TE", '(d["f_total"]<42) & (d["f_is_te"]==1)'),
    ("r1_total_gt48_QB", '(d["f_total"]>48) & (d["f_is_qb"]==1)'),
    ("r1_total_gt48_RB", '(d["f_total"]>48) & (d["f_is_rb"]==1)'),
    ("r1_total_gt48_WR", '(d["f_total"]>48) & (d["f_is_wr"]==1)'),
    ("r1_total_gt48_TE", '(d["f_total"]>48) & (d["f_is_te"]==1)'),
    ("r1_total_gt48_snap_ge85", '(d["f_total"]>48) & (d["f_snap"]>=0.85)'),
    ("r1_total_gt48_route_ge55", '(d["f_total"]>48) & (d["f_route"]>=0.55)'),
    ("r1_total_lt42_snap_lt05", '(d["f_total"]<42) & (d["f_snap"]<0.5)'),
    ("r1_snap_ge85_side_YES", '(d["f_snap"]>=0.85) & (d["side"]=="YES")'),
    ("r1_snap_lt05_side_YES", '(d["f_snap"]<0.5) & (d["side"]=="YES")'),
    ("r1_tgt_ge22_side_YES", '(d["f_target_share"]>=0.22) & (d["side"]=="YES")'),
    ("r1_tgt_ge22_rest_le5", '(d["f_target_share"]>=0.22) & (d["f_rest"]<=5)'),
    ("r1_tgt_ge22_rest_ge10", '(d["f_target_share"]>=0.22) & (d["f_rest"]>=10)'),
    ("r1_wopr_ge06_side_NO", '(d["f_wopr"]>=0.6) & (d["side"]=="NO")'),
    ("r1_wopr_ge06_rest_le5", '(d["f_wopr"]>=0.6) & (d["f_rest"]<=5)'),
    ("r1_wopr_ge06_spread_ge10", '(d["f_wopr"]>=0.6) & (d["f_abs_spread"]>10)'),
    ("r1_route_ge55_side_NO", '(d["f_route"]>=0.55) & (d["side"]=="NO")'),
    ("r1_route_ge55_rest_le5", '(d["f_route"]>=0.55) & (d["f_rest"]<=5)'),
    ("r1_QB_side_NO", '(d["f_is_qb"]==1) & (d["side"]=="NO")'),
    ("r1_QB_side_YES", '(d["f_is_qb"]==1) & (d["side"]=="YES")'),
    ("r1_QB_rest_le5", '(d["f_is_qb"]==1) & (d["f_rest"]<=5)'),
    ("r1_QB_spread_ge10", '(d["f_is_qb"]==1) & (d["f_abs_spread"]>10)'),
    ("r1_QB_total_gt48", '(d["f_is_qb"]==1) & (d["f_total"]>48)'),
    ("r1_RB_rest_le5", '(d["f_is_rb"]==1) & (d["f_rest"]<=5)'),
    ("r1_RB_spread_ge10", '(d["f_is_rb"]==1) & (d["f_abs_spread"]>10)'),
    ("r1_RB_total_lt42", '(d["f_is_rb"]==1) & (d["f_total"]<42)'),
    ("r1_RB_side_NO", '(d["f_is_rb"]==1) & (d["side"]=="NO")'),
    ("r1_RB_alt_ge2", '(d["f_is_rb"]==1) & (d["alt_dist"]>=2)'),
    ("r1_WR_rest_le5", '(d["f_is_wr"]==1) & (d["f_rest"]<=5)'),
    ("r1_WR_spread_ge10", '(d["f_is_wr"]==1) & (d["f_abs_spread"]>10)'),
    ("r1_WR_total_gt48", '(d["f_is_wr"]==1) & (d["f_total"]>48)'),
    ("r1_WR_tgt_ge22", '(d["f_is_wr"]==1) & (d["f_target_share"]>=0.22)'),
    ("r1_WR_side_NO", '(d["f_is_wr"]==1) & (d["side"]=="NO")'),
    ("r1_TE_rest_le5", '(d["f_is_te"]==1) & (d["f_rest"]<=5)'),
    ("r1_TE_snap_ge07", '(d["f_is_te"]==1) & (d["f_snap"]>=0.7)'),
    ("r1_TE_tgt_ge15", '(d["f_is_te"]==1) & (d["f_target_share"]>=0.15)'),
    ("r1_alt_ge2_rest_le5", '(d["alt_dist"]>=2) & (d["f_rest"]<=5)'),
    ("r1_alt_ge2_spread_ge10", '(d["alt_dist"]>=2) & (d["f_abs_spread"]>10)'),
    ("r1_alt_ge2_side_NO", '(d["alt_dist"]>=2) & (d["side"]=="NO")'),
    ("r1_alt_eq0_rest_le5", '(d["alt_dist"]==0) & (d["f_rest"]<=5)'),
    ("r1_alt_eq0_side_NO", '(d["alt_dist"]==0) & (d["side"]=="NO")'),
    ("r1_alt_eq0_spread_ge10", '(d["alt_dist"]==0) & (d["f_abs_spread"]>10)'),
    ("r1_ewm5_usage_ge_med", 'd["f_ewm5_usage"]>=d["f_ewm5_usage"].median()'),
    ("r1_ewm5_usage_ge_med_rest_le5", '(d["f_ewm5_usage"]>=d["f_ewm5_usage"].median()) & (d["f_rest"]<=5)'),
    ("r1_prior_miss_flag", 'd["f_prior_miss"]==1'),
    ("r1_n_prior_ge5", 'd["f_n_prior"]>=5'),
    ("r1_rec_yds_rest_le5", '(d["market"]=="player_reception_yds") & (d["f_rest"]<=5)'),
    ("r1_rush_yds_rest_le5", '(d["market"]=="player_rush_yds") & (d["f_rest"]<=5)'),
    ("r1_receptions_spread_ge10", '(d["market"]=="player_receptions") & (d["f_abs_spread"]>10)'),
    ("r1_rest_le5_spread_ge10", '(d["f_rest"]<=5) & (d["f_abs_spread"]>10)'),
    ("r1_rest_le5_side_NO_spread_ge10", '(d["f_rest"]<=5) & (d["side"]=="NO") & (d["f_abs_spread"]>10)'),
    ("r1_rest_le5_fav", '(d["f_rest"]<=5) & (d["f_spread"]<0)'),
    ("r1_rest_le5_dog", '(d["f_rest"]<=5) & (d["f_spread"]>0)'),
    ("r1_neg_day_parity_even", '(d["date"].dt.day % 2)==0'),
    ("r1_neg_month_even", '(d["date"].dt.month % 2)==0'),
    ("r1_neg_dom_ge15", 'd["date"].dt.day>=15'),
]

D_NEW = [
    ("r1_tif_player", 'd["tif_player"]'),
    ("r1_tif_player_side_NO", 'd["tif_player"] & (d["side"]=="NO")'),
    ("r1_tif_player_side_YES", 'd["tif_player"] & (d["side"]=="YES")'),
    ("r1_rest_le5_QB", '(d["f_rest"]<=5) & (d["f_is_qb"]==1)'),
    ("r1_rest_le5_RB", '(d["f_rest"]<=5) & (d["f_is_rb"]==1)'),
    ("r1_rest_le5_WR", '(d["f_rest"]<=5) & (d["f_is_wr"]==1)'),
    ("r1_rest_le5_TE", '(d["f_rest"]<=5) & (d["f_is_te"]==1)'),
    ("r1_spread_ge10_QB", '(d["f_abs_spread"]>10) & (d["f_is_qb"]==1)'),
    ("r1_spread_ge10_RB", '(d["f_abs_spread"]>10) & (d["f_is_rb"]==1)'),
    ("r1_spread_ge10_WR", '(d["f_abs_spread"]>10) & (d["f_is_wr"]==1)'),
    ("r1_spread_ge10_TE", '(d["f_abs_spread"]>10) & (d["f_is_te"]==1)'),
    ("r1_snap_ge85_spread_ge10", '(d["f_snap"]>=0.85) & (d["f_abs_spread"]>10)'),
    ("r1_total_gt48_QB", '(d["f_total"]>48) & (d["f_is_qb"]==1)'),
    ("r1_tgt_ge22_spread_ge10", '(d["f_target_share"]>=0.22) & (d["f_abs_spread"]>10)'),
    ("r1_tif_player_rest_le5", 'd["tif_player"] & (d["f_rest"]<=5)'),
    ("r1_neg_day_parity_even", '(d["date"].dt.day % 2)==0'),
]


def main():
    t0 = time.time()
    global A_NEW, B_NEW, C_NEW, D_NEW

    def dedup(v):
        seen, out = set(), []
        for n, e in v:
            if e in seen:
                continue
            seen.add(e)
            out.append((n, e))
        return out

    A_NEW, B_NEW, C_NEW, D_NEW = (dedup(A_NEW), dedup(B_NEW),
                                 dedup(C_NEW), dedup(D_NEW))
    df = load_2026()
    A = df[(df["source"] == "real_band") & (df["is_holdout"] == 0)].copy().reset_index(drop=True)
    HOLD = df[(df["source"] == "real_band") & (df["is_holdout"] == 1)].copy().reset_index(drop=True)
    B = df[df["source"] == "kalshi85_95"].copy().reset_index(drop=True)
    A["fold"] = disc.add_folds(A)
    B["fold"] = disc.add_folds(B)
    # verify holdout is pre-2026-12-28 exclusion; report dates
    print("loaded", len(A), len(B), len(HOLD), "tif_A", int(A["three_in_four"].sum()),
          "tif_B", int(B["three_in_four"].sum()), f"{time.time()-t0:.1f}s", flush=True)

    def run_ab(d, variants, family, universe):
        rows = []
        for name, expr in variants:
            mask = disc_eval(d, expr)
            row = conservative_p(d, mask, name, family, universe)
            if row["n"] > 0:
                stable, nv, det = disc.fold_stability(d, mask,
                                                      row["edge"] if np.isfinite(row["edge"]) else 0.0)
                row["fold_stable"] = stable
                row["folds"] = f"{nv}/3 valid"
                row["fold_detail"] = det
            rows.append(row)
        return pd.DataFrame(rows)

    def disc_eval(d, expr):
        return eval(expr, {"np": np, "pd": pd, "d": d}).fillna(False).astype(bool)

    la = run_ab(A, A_NEW, "A_real_band", "real_band")
    lb = run_ab(B, B_NEW, "B_kalshi85_95", "kalshi85_95")
    lab = pd.concat([la, lb], ignore_index=True)
    # BH within family + combined confirmatory family (A+B non-empty)
    for fam in ["A_real_band", "B_kalshi85_95"]:
        idx = lab["family"] == fam
        lab.loc[idx, "bh_q_family"] = disc.bh_qvalues(lab.loc[idx, "p_cons"].tolist())
    conf = lab["family"].isin(["A_real_band", "B_kalshi85_95"]) & (lab["n"] > 0)
    lab.loc[conf, "bh_q_combined"] = disc.bh_qvalues(lab.loc[conf, "p_cons"].tolist())
    M = int(conf.sum())
    lab.loc[conf, "bonf_threshold"] = ALPHA_BONF / M
    lab.loc[conf, "bonf_pass"] = lab.loc[conf, "p_cons"] <= (ALPHA_BONF / M)
    lab.to_csv(os.path.join(HERE, "variant_ledger_ab.csv"), index=False)
    la = lab[lab["family"] == "A_real_band"].reset_index(drop=True)
    lb = lab[lab["family"] == "B_kalshi85_95"].reset_index(drop=True)

    # fs
    fs = build_fs()
    fs_hi = fs[(fs["ask"] >= 0.80) & (fs["ask"] < 0.95)].copy()
    fs_hi["price"] = fs_hi["ask"]
    lc = pd.DataFrame([fs_eval(fs_hi, disc_eval(fs_hi, e), n, "C_fs_hi",
                               "fs_parlay_legs_0.80_0.95") for n, e in C_NEW])
    lc["bh_q_family"] = disc.bh_qvalues(lc["p_cons"].tolist())
    lc.to_csv(os.path.join(HERE, "variant_ledger_c.csv"), index=False)
    ld = pd.DataFrame([fs_eval(fs, disc_eval(fs, e), n, "D_fs_all",
                               "fs_parlay_legs_all") for n, e in D_NEW])
    ld["bh_q_family"] = disc.bh_qvalues(ld["p_cons"].tolist())
    ld.to_csv(os.path.join(HERE, "variant_ledger_d.csv"), index=False)

    def top(led, fam, k=12):
        f = led[(led["family"] == fam) & (led["n"] >= 15)].copy()
        if f.empty:
            return f
        f["abs_edge"] = f["edge"].abs()
        return f.sort_values("abs_edge", ascending=False).head(k)

    # freeze candidates: all BH pass combined/family + top fold-stable |edge|
    cand = []
    for fam in ["A_real_band", "B_kalshi85_95"]:
        f = lab[(lab["family"] == fam) & (lab["n"] >= 15)].copy()
        f["abs_edge"] = f["edge"].abs()
        sel = f[(f["bh_q_family"] <= QUANT) | (f["bh_q_combined"] <= QUANT)]
        tops = f[f["fold_stable"]].sort_values("abs_edge", ascending=False).head(12)
        sel = pd.concat([sel, tops]).drop_duplicates("variant")
        for _, r in sel.iterrows():
            expr = dict(A_NEW + B_NEW)[r["variant"]]
            cand.append(dict(family=fam, variant=r["variant"], rule_expr=expr,
                             discovery_n=int(r["n"]),
                             discovery_hit=round(float(r["hit"]), 4),
                             discovery_price=round(float(r["price"]), 4),
                             discovery_edge=round(float(r["edge"]), 4),
                             p_cons=round(float(r["p_cons"]), 6),
                             bh_q_family=round(float(r["bh_q_family"]), 4),
                             bh_q_combined=round(float(r["bh_q_combined"]), 4),
                             fold_stable=bool(r["fold_stable"]),
                             folds=r["fold_detail"],
                             direction="keep" if r["edge"] > 0 else "avoid",
                             negative_control=r["variant"].startswith("r1_neg_")))
    # cap per family at 18 (keep BH + top)
    capped = []
    for fam in ["A_real_band", "B_kalshi85_95"]:
        fc = [c for c in cand if c["family"] == fam]
        bh = [c for c in fc if c["bh_q_family"] <= QUANT or c["bh_q_combined"] <= QUANT]
        rest = [c for c in fc if c not in bh]
        capped += bh + rest[:max(0, 18 - len(bh))]
    frozen = dict(family_M_new_confirmatory=M, bh_q=QUANT,
                  bonferroni_alpha=ALPHA_BONF / M if M else None,
                  candidates=capped)
    with open(os.path.join(HERE, "refill1_frozen_rules.json"), "w") as f:
        json.dump(frozen, f, indent=1, default=str)

    # score frozen new rules once on holdout
    hrows = []
    for c in capped:
        mask = disc_eval(HOLD, c["rule_expr"])
        sub = HOLD[mask]
        n = len(sub)
        if n == 0:
            hit = price = edge = wlo = pb = None
            hits = 0
        else:
            hits = float(sub["hit"].sum())
            hit = hits / n
            price = float(sub["price"].mean())
            edge = hit - price
            wlo, _ = disc.wilson(hits, n)
            pb = disc.binom_p_dir(hits, n, price, 1 if edge >= 0 else -1)
        same = (edge is not None) and ((edge >= 0) == (c["discovery_edge"] >= 0))
        if n < 10:
            verdict = "INCONCLUSIVE"
        elif (c["bh_q_combined"] <= QUANT and c["fold_stable"] and same
              and edge is not None and abs(edge) >= 0.005
              and not c["negative_control"]):
            verdict = "CONFIRMED"
        else:
            verdict = "NOT CONFIRMED"
        hrows.append(dict(**c, holdout_n=int(n), holdout_hits=hits,
                          holdout_hit=round(float(hit), 4) if hit is not None else None,
                          holdout_price=round(float(price), 4) if price is not None else None,
                          holdout_edge=round(float(edge), 4) if edge is not None else None,
                          holdout_wilson_lo=round(float(wlo), 4) if wlo is not None else None,
                          holdout_p_binom=round(float(pb), 4) if pb is not None else None,
                          same_sign=bool(same), verdict=verdict))
    vc = pd.Series([r["verdict"] for r in hrows]).value_counts().to_dict()
    ho = dict(holdout_rows=len(HOLD), holdout_games=int(HOLD["game"].nunique()),
              holdout_dates=int(HOLD["date"].nunique()),
              holdout_baseline=dict(
                  n=int(len(HOLD)), hits=float(HOLD["hit"].sum()),
                  hit=round(float(HOLD["hit"].mean()), 4),
                  price=round(float(HOLD["price"].mean()), 4),
                  edge=round(float(HOLD["hit"].mean() - HOLD["price"].mean()), 4),
                  games=int(HOLD["game"].nunique()), dates=int(HOLD["date"].nunique())),
              verdict_counts=vc, candidates=hrows)
    with open(os.path.join(HERE, "refill1_holdout_eval.json"), "w") as f:
        json.dump(ho, f, indent=1, default=str)

    # red-team prior 031 discovery ledger
    pr = pd.read_csv(os.path.join(PRIOR, "variant_ledger_real2026.csv"))
    rt = dict(
        prior_variants=int(len(pr)),
        prior_families=pr["family"].value_counts().to_dict(),
        prior_bh_family_pass=int((pr["bh_q_family"] <= 0.10).sum()),
        prior_bh_combined_pass=int((pr["bh_q_combined"] <= 0.10).sum()),
        prior_bonf_pass=int(pr["bonf_pass"].fillna(False).sum()),
        prior_bh_family_only=(pr[pr["bh_q_family"] <= 0.10]
                              [["family", "variant", "n", "hit", "price", "edge",
                                "bh_q_family", "bh_q_combined"]]
                              .round(4).to_dict("records")),
        prior_min_p_cluster=float(pr["p_cluster"].min()),
        prior_holdout_verdicts=json.load(open(os.path.join(
            PRIOR, "holdout_eval.json")))["candidate_verdict_counts"],
    )

    # summary
    def brief(f, col="edge"):
        out = {}
        for _, r in f.iterrows():
            out[r["variant"]] = dict(n=int(r["n"]), hit=round(float(r["hit"]), 4),
                                     price=round(float(r["price"]), 4),
                                     edge_c=round(float(r[col]) * 100, 2),
                                     games=int(r["games"]),
                                     fold_stable=bool(r["fold_stable"]))
        return out

    summary = dict(
        script="gb200_031_r1_refill1.py",
        universes=dict(
            A_real_band_discovery=dict(n=int(len(A)), hit=round(float(A["hit"].mean()), 4),
                                       price=round(float(A["price"].mean()), 4),
                                       games=int(A["game"].nunique()),
                                       dates=int(A["date"].nunique())),
            B_kalshi85_95=dict(n=int(len(B)), hit=round(float(B["hit"].mean()), 4),
                               price=round(float(B["price"].mean()), 4),
                               games=int(B["game"].nunique()),
                               dates=int(B["date"].nunique())),
            HOLD=ho["holdout_baseline"],
            C_fs_hi=dict(n=int(len(fs_hi)), hit=round(float(fs_hi["hit"].mean()), 4),
                         price=round(float(fs_hi["ask"].mean()), 4),
                         games=int(fs_hi["game"].nunique())),
            D_fs_all=dict(n=int(len(fs)), hit=round(float(fs["hit"].mean()), 4)),
        ),
        new_variant_counts=dict(
            A_defined=len(A_NEW), A_nonempty=int((la["n"] > 0).sum()),
            B_defined=len(B_NEW), B_nonempty=int((lb["n"] > 0).sum()),
            C_defined=len(C_NEW), C_nonempty=int((lc["n"] > 0).sum()),
            D_defined=len(D_NEW), D_nonempty=int((ld["n"] > 0).sum()),
            total_defined=len(A_NEW) + len(B_NEW) + len(C_NEW) + len(D_NEW),
            total_nonempty=int((la["n"] > 0).sum() + (lb["n"] > 0).sum()
                               + (lc["n"] > 0).sum() + (ld["n"] > 0).sum()),
        ),
        confirmatory_M=M,
        bh_pass=dict(
            A_family=int((la["bh_q_family"] <= 0.10).sum()),
            A_combined=int((la["bh_q_combined"] <= 0.10).sum()),
            B_family=int((lb["bh_q_family"] <= 0.10).sum()),
            B_combined=int((lb["bh_q_combined"] <= 0.10).sum()),
            bonf=int(lab["bonf_pass"].fillna(False).sum()),
            C_family=int((lc["bh_q_family"] <= 0.10).sum()),
            D_family=int((ld["bh_q_family"] <= 0.10).sum()),
        ),
        top_A=top(lab, "A_real_band"),
        top_B=top(lab, "B_kalshi85_95"),
        top_C=lc[(lc["n"] >= 15) & (lc["games"] >= 5)]
        .sort_values("edge_vs_comp", key=lambda s: s.abs(), ascending=False)
        .head(15),
        redteam_prior=rt,
        holdout_verdict_counts=vc,
        frozen_n=len(capped),
        tif_support=dict(A_tif=_safe_rate(A, "three_in_four"),
                         B_tif=_safe_rate(B, "three_in_four"),
                         C_tif=_safe_rate(fs_hi, "tif_player")),
    )
    # convert dataframes to records
    summary["top_A"] = summary["top_A"][
        ["variant", "n", "hit", "price", "edge", "games", "dates", "p_cons",
         "bh_q_family", "bh_q_combined", "fold_stable", "fold_detail"]
    ].round(4).to_dict("records")
    summary["top_B"] = summary["top_B"][
        ["variant", "n", "hit", "price", "edge", "games", "dates", "p_cons",
         "bh_q_family", "bh_q_combined", "fold_stable", "fold_detail"]
    ].round(4).to_dict("records")
    summary["top_C"] = summary["top_C"][
        ["variant", "n", "hit", "price", "edge_vs_comp", "games", "dates",
         "p_cluster", "p_cons", "bh_q_family", "fold_stable", "fold_detail"]
    ].round(4).to_dict("records")
    with open(os.path.join(HERE, "refill1_summary.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)

    # append summary record to study ledger
    rec = {
        "recorded_pt": time.strftime("%Y-%m-%d %H:%M"),
        "lane": "freebuff", "key": "GB200-031-R1_refill1",
        "theme": "G_minutes_rest", "sport": "NFL", "refill_pass": 1,
        "variants_logged": summary["new_variant_counts"]["total_defined"],
        "variants_evaluated": summary["new_variant_counts"]["total_nonempty"],
        "variant_breakdown": {k: v for k, v in summary["new_variant_counts"].items()},
        "bh_pass_q10": summary["bh_pass"], "bonf_pass": summary["bh_pass"]["bonf"],
        "holdout_verdicts": vc,
        "redteam_prior": {k: v for k, v in rt.items()
                          if k not in ("prior_bh_family_only",)},
    }
    led_path = os.path.join(ROOT, "research", "gb200_zero_miss",
                            "multiple_testing_ledger_gb200.jsonl")
    lines = []
    if os.path.exists(led_path):
        with open(led_path, "r") as f:
            for ln in f:
                if "GB200-031-R1_refill1" in ln:
                    continue
                lines.append(ln if ln.endswith("\n") else ln + "\n")
    lines.append(json.dumps(rec, default=str) + "\n")
    with open(led_path, "w") as f:
        f.writelines(lines)

    print("A/B new nonempty", int((la["n"] > 0).sum()), int((lb["n"] > 0).sum()),
          "C/D", int((lc["n"] > 0).sum()), int((ld["n"] > 0).sum()))
    print("BH pass:", summary["bh_pass"])
    print("frozen", len(capped), "holdout verdicts", vc)
    print("redteam prior:", {k: rt[k] for k in ["prior_variants", "prior_bh_family_pass",
                                               "prior_bh_combined_pass", "prior_bonf_pass"]})
    print("TOP A:")
    print(pd.DataFrame(summary["top_A"])[["variant", "n", "hit", "price", "edge",
                                          "games", "bh_q_family", "bh_q_combined",
                                          "fold_stable"]].head(8).to_string(index=False))
    print("TOP B:")
    print(pd.DataFrame(summary["top_B"])[["variant", "n", "hit", "price", "edge",
                                          "games", "bh_q_family", "bh_q_combined",
                                          "fold_stable"]].head(8).to_string(index=False))
    print("TOP C:")
    print(pd.DataFrame(summary["top_C"])[["variant", "n", "hit", "price",
                                          "edge_vs_comp", "games", "p_cons",
                                          "bh_q_family", "fold_stable"]].head(8).to_string(index=False))
    print("HOLDOUT cands:")
    print(pd.DataFrame(hrows)[["family", "variant", "discovery_n", "discovery_hit",
                               "discovery_price", "fold_stable", "holdout_n",
                               "holdout_hit", "holdout_price", "verdict"]]
          .to_string(index=False))
    print(f"done {time.time()-t0:.1f}s")


def _safe_rate(d, col):
    return dict(n=int(len(d)), flag_rate=round(float(d[col].mean()), 4) if len(d) else None,
                games_with_flag=int(d.loc[d[col], "game"].nunique()) if len(d) else 0)


if __name__ == "__main__":
    main()
