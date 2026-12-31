"""GB200-031-R2 refill pass 2 — NFL G_minutes_rest NEW variants + red-team.

Research only.  Reads derived extracts read-only; never opens/writes databases.
Writes only under research/freebuff_runs/00_FBQ-GB200-031-R2_work/
and appends one summary line to the study multiple-testing ledger.
"""
from __future__ import annotations

import hashlib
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
PRIOR0 = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-031_work")
PRIOR1 = os.path.join(ROOT, "research", "freebuff_runs",
                      "00_FBQ-GB200-031-R1_refill1_work")
HERE = os.path.join(ROOT, "research", "freebuff_runs",
                    "00_FBQ-GB200-031-R2_work")
os.makedirs(HERE, exist_ok=True)
sys.path.insert(0, PRIOR0)
sys.path.insert(0, PRIOR1)
import gb200_031_discovery as disc  # noqa: E402
import gb200_031_r1_refill1 as r1  # noqa: E402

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


def add_schedule_features(df):
    """New pregame-knowable 2026 schedule features from data/raw/nfl_games.csv.

    - very short rest (<=4), mini-bye (10-12), opponent rest extremes
    - schedule density 4-in-14 / 4-in-21 days
    - previous / next game location and next-game turnaround (look-ahead / pre-bye)
    - implied team total from pregame total_line and team_spread
    """
    g = pd.read_csv(os.path.join(ROOT, "data", "raw", "nfl_games.csv"),
                    usecols=["season", "game_type", "gameday", "away_team",
                             "home_team"], low_memory=False)
    g26 = g[(g.season == 2026) & (g.game_type == "REG")].copy()
    g26["gameday"] = pd.to_datetime(g26["gameday"])
    team_games = defaultdict(list)
    for _, r in g26.iterrows():
        dt = r["gameday"]
        team_games[str(r["home_team"])].append((dt, True))
        team_games[str(r["away_team"])].append((dt, False))
    prev_away_map = {}
    dense14_map = {}
    dense21_map = {}
    next_days_map = {}
    next_away_map = {}
    for team, games in team_games.items():
        games = sorted(games)
        ds = [x[0] for x in games]
        for i, (dt, is_home) in enumerate(games):
            prev_away = (not games[i - 1][1]) if i > 0 else False
            prev_away_map[(team, dt)] = prev_away
            prior14 = sum(1 for x in ds if 0 < (dt - x).days <= 14)
            prior21 = sum(1 for x in ds if 0 < (dt - x).days <= 21)
            dense14_map[(team, dt)] = prior14 >= 3   # 4 games incl current in 14d
            dense21_map[(team, dt)] = prior21 >= 3   # 4 games incl current in 21d
            if i + 1 < len(ds):
                nd = (ds[i + 1] - dt).days
                next_days_map[(team, dt)] = nd
                next_away_map[(team, dt)] = not games[i + 1][1]
            else:
                next_days_map[(team, dt)] = np.nan
                next_away_map[(team, dt)] = False
    df["gdate2"] = pd.to_datetime(df["gdate"])
    n = len(df)
    prev_away = np.zeros(n, dtype=bool)
    d14 = np.zeros(n, dtype=bool)
    d21 = np.zeros(n, dtype=bool)
    next_days = np.full(n, np.nan)
    next_away = np.zeros(n, dtype=bool)
    teams = df["team"].astype(str).to_numpy()
    gdates = df["gdate2"].to_numpy()
    for i in range(n):
        tm = teams[i]
        dt = gdates[i]
        if tm == "nan" or pd.isna(dt):
            continue
        key = (tm, dt)
        prev_away[i] = prev_away_map.get(key, False)
        d14[i] = dense14_map.get(key, False)
        d21[i] = dense21_map.get(key, False)
        next_days[i] = next_days_map.get(key, np.nan)
        next_away[i] = next_away_map.get(key, False)
    df["prev_away"] = prev_away
    df["dense_4in14"] = d14
    df["dense_4in21"] = d21
    df["days_to_next"] = next_days
    df["next_away"] = next_away
    df["next_short"] = next_days <= 4
    df["next_long"] = next_days >= 10
    # rest buckets
    df["very_short_rest"] = df["team_rest"] <= 4
    df["rest_eq5"] = df["team_rest"] == 5
    df["rest_10_12"] = (df["team_rest"] >= 10) & (df["team_rest"] <= 12)
    df["opp_rest_le4"] = df["opp_rest"] <= 4
    df["opp_rest_ge13"] = df["opp_rest"] >= 13
    df["both_short"] = (df["team_rest"] <= 5) & (df["opp_rest"] <= 5)
    df["team_short_opp_long"] = (df["team_rest"] <= 5) & (df["opp_rest"] >= 10)
    df["team_long_opp_short"] = (df["team_rest"] >= 10) & (df["opp_rest"] <= 5)
    df["rest_diff_eq0"] = df["rest_diff"] == 0
    df["rest_diff_ge2"] = df["rest_diff"] >= 2
    df["rest_diff_le_m2"] = df["rest_diff"] <= -2
    df["rest_diff_ge5"] = df["rest_diff"] >= 5
    df["rest_diff_le_m5"] = df["rest_diff"] <= -5
    df["road2"] = (df["is_home"] == False) & df["prev_away"]
    df["home2"] = (df["is_home"] == True) & (~df["prev_away"])
    # implied team total (pregame): total/2 - team_spread/2
    df["team_implied"] = df["total_line"] / 2.0 - df["team_spread"] / 2.0
    df["implied_le17"] = df["team_implied"] <= 17
    df["implied_le19"] = df["team_implied"] <= 19
    df["implied_ge24"] = df["team_implied"] >= 24
    df["implied_ge27"] = df["team_implied"] >= 27
    df["abs_spread_le2_5"] = df["abs_spread"] <= 2.5
    df["spread_mid_3_7"] = (df["abs_spread"] > 3) & (df["abs_spread"] < 7)
    df["abs_spread_ge13_5"] = df["abs_spread"] >= 13.5
    df["fav_big"] = (df["team_fav"] == True) & (df["abs_spread"] >= 7)
    df["dog_big"] = (df["team_dog"] == True) & (df["abs_spread"] >= 7)
    df["week_ge14"] = df["week"] >= 14
    df["week_ge15"] = df["week"] >= 15
    df["sun"] = df["weekday"] == 6
    df["fri"] = df["weekday"] == 4
    # lead_h (real band only)
    df["lead_le1"] = df["lead_h"] <= 1
    df["lead_1_6"] = (df["lead_h"] > 1) & (df["lead_h"] <= 6)
    df["lead_ge12"] = df["lead_h"] >= 12
    # quote_minutes (Kalshi only)
    df["quote_le2"] = df["quote_minutes"] <= 2
    df["quote_2_15"] = (df["quote_minutes"] > 2) & (df["quote_minutes"] <= 15)
    df["quote_le60"] = df["quote_minutes"] <= 60
    df["quote_gt120"] = df["quote_minutes"] > 120
    # model/cal (A only)
    df["model_p_ge_090"] = df["model_p"] >= 0.90
    df["cal_p_ge_090"] = df["cal_p"] >= 0.90
    df["cal_minus_price_ge03"] = (df["cal_p"] - df["price"]) >= 0.03
    df["cal_minus_price_le_m05"] = (df["cal_p"] - df["price"]) <= -0.05
    df["model_minus_cal_ge0"] = (df["model_p"] - df["cal_p"]) >= 0
    df["model_cal_high"] = (df["model_p"] >= 0.90) & (df["cal_p"] >= 0.90)
    return df


def load_2026():
    df = disc.load_all()
    df = disc.add_trailing(df)
    df["game"] = df["gfull"]
    df = r1.add_tif_2026(df)
    df["opp_short"] = df["opp_rest"] <= 5
    df["opp_long"] = df["opp_rest"] >= 10
    df["rest_diff_ge0"] = df["rest_diff"] >= 0
    rraw = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
    rn = rraw[rraw["sport"].astype(str).str.lower() == "nfl"].copy()
    rn = rn[(rn["price"] >= 0.80) & (rn["price"] < 0.95)].copy()
    rn["date"] = rn["placed_date"].astype(str)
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
    df = add_schedule_features(df)
    return df


# ---------------- NEW variants (r2_ prefix; new feature families only) ----------
A_NEW = [
    # rest / schedule density / travel / look-ahead
    ("r2_very_short_rest", 'd["very_short_rest"]'),
    ("r2_rest_eq5", 'd["rest_eq5"]'),
    ("r2_rest_10_12", 'd["rest_10_12"]'),
    ("r2_opp_rest_le4", 'd["opp_rest_le4"]'),
    ("r2_opp_rest_ge13", 'd["opp_rest_ge13"]'),
    ("r2_both_short", 'd["both_short"]'),
    ("r2_team_short_opp_long", 'd["team_short_opp_long"]'),
    ("r2_team_long_opp_short", 'd["team_long_opp_short"]'),
    ("r2_rest_diff_eq0", 'd["rest_diff_eq0"]'),
    ("r2_rest_diff_ge2", 'd["rest_diff_ge2"]'),
    ("r2_rest_diff_le_m2", 'd["rest_diff_le_m2"]'),
    ("r2_rest_diff_ge5", 'd["rest_diff_ge5"]'),
    ("r2_rest_diff_le_m5", 'd["rest_diff_le_m5"]'),
    ("r2_dense_4in14", 'd["dense_4in14"]'),
    ("r2_dense_4in21", 'd["dense_4in21"]'),
    ("r2_prev_away", 'd["prev_away"]'),
    ("r2_road2", 'd["road2"]'),
    ("r2_home2", 'd["home2"]'),
    ("r2_next_short", 'd["next_short"]'),
    ("r2_next_long", 'd["next_long"]'),
    ("r2_next_away", 'd["next_away"]'),
    ("r2_tif_prev_away", 'd["three_in_four"] & d["prev_away"]'),
    ("r2_tif_road2", 'd["three_in_four"] & d["road2"]'),
    ("r2_tif_home", 'd["three_in_four"] & (d["is_home"]==True)'),
    ("r2_tif_away", 'd["three_in_four"] & (d["is_home"]==False)'),
    ("r2_tif_opp_tif", 'd["three_in_four"] & d["opp_three_in_four"]'),
    ("r2_tif_next_short", 'd["three_in_four"] & d["next_short"]'),
    ("r2_tif_opp_short", 'd["three_in_four"] & d["opp_short"]'),
    ("r2_tif_rest_diff_neg", 'd["three_in_four"] & (d["rest_diff"]<0)'),
    # spread / implied team total / blowout proxies
    ("r2_abs_spread_le2_5", 'd["abs_spread_le2_5"]'),
    ("r2_spread_mid_3_7", 'd["spread_mid_3_7"]'),
    ("r2_abs_spread_ge13_5", 'd["abs_spread_ge13_5"]'),
    ("r2_fav_big", 'd["fav_big"]'),
    ("r2_dog_big", 'd["dog_big"]'),
    ("r2_implied_le17", 'd["implied_le17"]'),
    ("r2_implied_le19", 'd["implied_le19"]'),
    ("r2_implied_ge24", 'd["implied_ge24"]'),
    ("r2_implied_ge27", 'd["implied_ge27"]'),
    ("r2_implied_le19_fav", 'd["implied_le19"] & d["team_fav"]'),
    ("r2_implied_ge24_dog", 'd["implied_ge24"] & d["team_dog"]'),
    ("r2_implied_le19_Receiving", 'd["implied_le19"] & (d["stat_family2"]=="Receiving")'),
    ("r2_implied_le19_Rushing", 'd["implied_le19"] & (d["stat_family2"]=="Rushing")'),
    ("r2_implied_le19_Passing", 'd["implied_le19"] & (d["stat_family2"]=="Passing")'),
    ("r2_implied_ge24_Passing", 'd["implied_ge24"] & (d["stat_family2"]=="Passing")'),
    ("r2_implied_ge24_Receiving", 'd["implied_ge24"] & (d["stat_family2"]=="Receiving")'),
    ("r2_implied_ge24_side_yes", 'd["implied_ge24"] & (d["side"]=="yes")'),
    ("r2_implied_le19_side_no", 'd["implied_le19"] & (d["side"]=="no")'),
    ("r2_implied_ge24_short_rest", 'd["implied_ge24"] & d["short_rest"]'),
    ("r2_implied_le19_long_rest", 'd["implied_le19"] & d["long_rest"]'),
    ("r2_spread_mid_prop", 'd["spread_mid_3_7"] & d["is_prop"]'),
    ("r2_spread_mid_side_no", 'd["spread_mid_3_7"] & (d["side"]=="no")'),
    ("r2_abs_spread_ge13_5_side_no", 'd["abs_spread_ge13_5"] & (d["side"]=="no")'),
    ("r2_abs_spread_ge13_5_prop", 'd["abs_spread_ge13_5"] & d["is_prop"]'),
    ("r2_dog_big_prop", 'd["dog_big"] & d["is_prop"]'),
    ("r2_fav_big_prop", 'd["fav_big"] & d["is_prop"]'),
    # week / weekday
    ("r2_week_ge14", 'd["week_ge14"]'),
    ("r2_week_ge15", 'd["week_ge15"]'),
    ("r2_week_ge14_short_rest", 'd["week_ge14"] & d["short_rest"]'),
    ("r2_week_ge14_prop", 'd["week_ge14"] & d["is_prop"]'),
    ("r2_week_ge15_side_yes", 'd["week_ge15"] & (d["side"]=="yes")'),
    ("r2_sun", 'd["sun"]'),
    ("r2_sun_prop", 'd["sun"] & d["is_prop"]'),
    ("r2_sun_side_no", 'd["sun"] & (d["side"]=="no")'),
    ("r2_sun_short_rest", 'd["sun"] & d["short_rest"]'),
    ("r2_fri", 'd["fri"]'),
    # prior-date form / line relation (strictly prior, pregame)
    ("r2_has_prior", 'd["has_prior"]'),
    ("r2_prior_hit_low", 'd["prior_hit"] < 0.85'),
    ("r2_prior_hit_high", 'd["prior_hit"] >= 0.95'),
    ("r2_line_rel_hi", 'd["line_rel"] > 1.15'),
    ("r2_line_rel_lo", 'd["line_rel"] < 0.85'),
    ("r2_prior_ge2", 'd["prior_games"] >= 2'),
    ("r2_prior_eq0", 'd["prior_games"] == 0'),
    ("r2_prior_hit_high_short_rest", '(d["prior_hit"] >= 0.95) & d["short_rest"]'),
    ("r2_prior_hit_high_rest_le5", '(d["prior_hit"] >= 0.95) & (d["team_rest"]<=5)'),
    ("r2_prior_hit_low_short_rest", '(d["prior_hit"] < 0.85) & d["short_rest"]'),
    ("r2_line_rel_lo_short_rest", '(d["line_rel"] < 0.85) & d["short_rest"]'),
    ("r2_line_rel_lo_prop", '(d["line_rel"] < 0.85) & d["is_prop"]'),
    ("r2_line_rel_hi_prop", '(d["line_rel"] > 1.15) & d["is_prop"]'),
    ("r2_prior_eq0_prop", '(d["prior_games"] == 0) & d["is_prop"]'),
    ("r2_prior_ge2_side_no", '(d["prior_games"] >= 2) & (d["side"]=="no")'),
    ("r2_prior_hit_low_side_yes", '(d["prior_hit"] < 0.85) & (d["side"]=="yes")'),
    ("r2_line_rel_lo_total_le41", '(d["line_rel"] < 0.85) & d["total_le41"]'),
    ("r2_line_rel_hi_total_ge47", '(d["line_rel"] > 1.15) & d["total_ge47"]'),
    ("r2_prior_hit_high_tif", '(d["prior_hit"] >= 0.95) & d["three_in_four"]'),
    ("r2_prior_hit_high_spread_ge7", '(d["prior_hit"] >= 0.95) & d["spread_ge7"]'),
    ("r2_prior_hit_low_spread_ge7", '(d["prior_hit"] < 0.85) & d["spread_ge7"]'),
    # entry timing / model / cal / injury / protected / live
    ("r2_lead_le1", 'd["lead_le1"]'),
    ("r2_lead_1_6", 'd["lead_1_6"]'),
    ("r2_lead_ge12", 'd["lead_ge12"]'),
    ("r2_lead_le1_short_rest", 'd["lead_le1"] & d["short_rest"]'),
    ("r2_lead_le1_tif", 'd["lead_le1"] & d["three_in_four"]'),
    ("r2_lead_ge12_prop", 'd["lead_ge12"] & d["is_prop"]'),
    ("r2_lead_ge12_side_yes", 'd["lead_ge12"] & (d["side"]=="yes")'),
    ("r2_model_p_ge_090", 'd["model_p_ge_090"]'),
    ("r2_cal_p_ge_090", 'd["cal_p_ge_090"]'),
    ("r2_cal_minus_price_ge03", 'd["cal_minus_price_ge03"]'),
    ("r2_cal_minus_price_le_m05", 'd["cal_minus_price_le_m05"]'),
    ("r2_model_minus_cal_ge0", 'd["model_minus_cal_ge0"]'),
    ("r2_model_cal_high", 'd["model_cal_high"]'),
    ("r2_injury_active_short_rest", 'd["injury_active"] & d["short_rest"]'),
    ("r2_injury_active_spread_ge7", 'd["injury_active"] & d["spread_ge7"]'),
    ("r2_injury_active_side_no", 'd["injury_active"] & (d["side"]=="no")'),
    ("r2_protected_tif", '(d["prot"]==True) & d["three_in_four"]'),
    ("r2_protected_side_no", '(d["prot"]==True) & (d["side"]=="no")'),
    ("r2_protected_prop", '(d["prot"]==True) & d["is_prop"]'),
    ("r2_protected_total_le41", '(d["prot"]==True) & d["total_le41"]'),
    ("r2_live_tif", '(d["live"]==True) & d["three_in_four"]'),
    ("r2_live_prop_no", '(d["live"]==True) & d["is_prop"] & (d["side"]=="no")'),
    ("r2_live_short_rest", '(d["live"]==True) & d["short_rest"]'),
    ("r2_live_total_le41", '(d["live"]==True) & d["total_le41"]'),
    ("r2_live_spread_ge10", '(d["live"]==True) & d["spread_ge10"]'),
    # negative controls (noise)
    ("r2_neg_week_mod3", '(d["week"] % 3)==0'),
    ("r2_neg_day_mod3", '(d["gdate"].dt.day % 3)==0'),
]

B_NEW = [
    ("r2_very_short_rest", 'd["very_short_rest"]'),
    ("r2_rest_eq5", 'd["rest_eq5"]'),
    ("r2_rest_10_12", 'd["rest_10_12"]'),
    ("r2_opp_rest_le4", 'd["opp_rest_le4"]'),
    ("r2_opp_rest_ge13", 'd["opp_rest_ge13"]'),
    ("r2_both_short", 'd["both_short"]'),
    ("r2_team_short_opp_long", 'd["team_short_opp_long"]'),
    ("r2_team_long_opp_short", 'd["team_long_opp_short"]'),
    ("r2_rest_diff_eq0", 'd["rest_diff_eq0"]'),
    ("r2_rest_diff_ge2", 'd["rest_diff_ge2"]'),
    ("r2_rest_diff_le_m2", 'd["rest_diff_le_m2"]'),
    ("r2_rest_diff_ge5", 'd["rest_diff_ge5"]'),
    ("r2_rest_diff_le_m5", 'd["rest_diff_le_m5"]'),
    ("r2_dense_4in14", 'd["dense_4in14"]'),
    ("r2_dense_4in21", 'd["dense_4in21"]'),
    ("r2_prev_away", 'd["prev_away"]'),
    ("r2_road2", 'd["road2"]'),
    ("r2_home2", 'd["home2"]'),
    ("r2_next_short", 'd["next_short"]'),
    ("r2_next_long", 'd["next_long"]'),
    ("r2_next_away", 'd["next_away"]'),
    ("r2_tif_prev_away", 'd["three_in_four"] & d["prev_away"]'),
    ("r2_tif_road2", 'd["three_in_four"] & d["road2"]'),
    ("r2_tif_home", 'd["three_in_four"] & (d["is_home"]==True)'),
    ("r2_tif_away", 'd["three_in_four"] & (d["is_home"]==False)'),
    ("r2_tif_opp_tif", 'd["three_in_four"] & d["opp_three_in_four"]'),
    ("r2_tif_next_short", 'd["three_in_four"] & d["next_short"]'),
    ("r2_tif_opp_short", 'd["three_in_four"] & d["opp_short"]'),
    ("r2_tif_rest_diff_neg", 'd["three_in_four"] & (d["rest_diff"]<0)'),
    ("r2_abs_spread_le2_5", 'd["abs_spread_le2_5"]'),
    ("r2_spread_mid_3_7", 'd["spread_mid_3_7"]'),
    ("r2_abs_spread_ge13_5", 'd["abs_spread_ge13_5"]'),
    ("r2_fav_big", 'd["fav_big"]'),
    ("r2_dog_big", 'd["dog_big"]'),
    ("r2_implied_le17", 'd["implied_le17"]'),
    ("r2_implied_le19", 'd["implied_le19"]'),
    ("r2_implied_ge24", 'd["implied_ge24"]'),
    ("r2_implied_ge27", 'd["implied_ge27"]'),
    ("r2_implied_le19_Receiving", 'd["implied_le19"] & (d["stat_family2"]=="Receiving")'),
    ("r2_implied_le19_Rushing", 'd["implied_le19"] & (d["stat_family2"]=="Rushing")'),
    ("r2_implied_le19_Passing", 'd["implied_le19"] & (d["stat_family2"]=="Passing")'),
    ("r2_implied_ge24_Passing", 'd["implied_ge24"] & (d["stat_family2"]=="Passing")'),
    ("r2_implied_ge24_Receiving", 'd["implied_ge24"] & (d["stat_family2"]=="Receiving")'),
    ("r2_implied_ge24_side_yes", 'd["implied_ge24"] & (d["side"]=="yes")'),
    ("r2_implied_le19_side_no", 'd["implied_le19"] & (d["side"]=="no")'),
    ("r2_implied_ge24_short_rest", 'd["implied_ge24"] & d["short_rest"]'),
    ("r2_implied_le19_long_rest", 'd["implied_le19"] & d["long_rest"]'),
    ("r2_spread_mid_prop", 'd["spread_mid_3_7"] & d["is_prop"]'),
    ("r2_spread_mid_side_no", 'd["spread_mid_3_7"] & (d["side"]=="no")'),
    ("r2_abs_spread_ge13_5_side_no", 'd["abs_spread_ge13_5"] & (d["side"]=="no")'),
    ("r2_abs_spread_ge13_5_prop", 'd["abs_spread_ge13_5"] & d["is_prop"]'),
    ("r2_dog_big_prop", 'd["dog_big"] & d["is_prop"]'),
    ("r2_fav_big_prop", 'd["fav_big"] & d["is_prop"]'),
    ("r2_week_ge14", 'd["week_ge14"]'),
    ("r2_week_ge15", 'd["week_ge15"]'),
    ("r2_week_ge14_short_rest", 'd["week_ge14"] & d["short_rest"]'),
    ("r2_week_ge14_prop", 'd["week_ge14"] & d["is_prop"]'),
    ("r2_week_ge15_side_yes", 'd["week_ge15"] & (d["side"]=="yes")'),
    ("r2_sun", 'd["sun"]'),
    ("r2_sun_prop", 'd["sun"] & d["is_prop"]'),
    ("r2_sun_side_no", 'd["sun"] & (d["side"]=="no")'),
    ("r2_sun_short_rest", 'd["sun"] & d["short_rest"]'),
    ("r2_fri", 'd["fri"]'),
    ("r2_has_prior", 'd["has_prior"]'),
    ("r2_prior_hit_low", 'd["prior_hit"] < 0.85'),
    ("r2_prior_hit_high", 'd["prior_hit"] >= 0.95'),
    ("r2_line_rel_hi", 'd["line_rel"] > 1.15'),
    ("r2_line_rel_lo", 'd["line_rel"] < 0.85'),
    ("r2_prior_ge2", 'd["prior_games"] >= 2'),
    ("r2_prior_eq0", 'd["prior_games"] == 0'),
    ("r2_prior_hit_high_short_rest", '(d["prior_hit"] >= 0.95) & d["short_rest"]'),
    ("r2_prior_hit_high_rest_le5", '(d["prior_hit"] >= 0.95) & (d["team_rest"]<=5)'),
    ("r2_prior_hit_low_short_rest", '(d["prior_hit"] < 0.85) & d["short_rest"]'),
    ("r2_line_rel_lo_short_rest", '(d["line_rel"] < 0.85) & d["short_rest"]'),
    ("r2_line_rel_lo_prop", '(d["line_rel"] < 0.85) & d["is_prop"]'),
    ("r2_line_rel_hi_prop", '(d["line_rel"] > 1.15) & d["is_prop"]'),
    ("r2_prior_eq0_prop", '(d["prior_games"] == 0) & d["is_prop"]'),
    ("r2_prior_ge2_side_no", '(d["prior_games"] >= 2) & (d["side"]=="no")'),
    ("r2_prior_hit_low_side_yes", '(d["prior_hit"] < 0.85) & (d["side"]=="yes")'),
    ("r2_line_rel_lo_total_le41", '(d["line_rel"] < 0.85) & d["total_le41"]'),
    ("r2_line_rel_hi_total_ge47", '(d["line_rel"] > 1.15) & d["total_ge47"]'),
    ("r2_prior_hit_high_tif", '(d["prior_hit"] >= 0.95) & d["three_in_four"]'),
    ("r2_prior_hit_high_spread_ge7", '(d["prior_hit"] >= 0.95) & d["spread_ge7"]'),
    ("r2_prior_hit_low_spread_ge7", '(d["prior_hit"] < 0.85) & d["spread_ge7"]'),
    ("r2_quote_le2", 'd["quote_le2"]'),
    ("r2_quote_2_15", 'd["quote_2_15"]'),
    ("r2_quote_le60", 'd["quote_le60"]'),
    ("r2_quote_gt120", 'd["quote_gt120"]'),
    ("r2_quote_le2_short_rest", 'd["quote_le2"] & d["short_rest"]'),
    ("r2_quote_le2_tif", 'd["quote_le2"] & d["three_in_four"]'),
    ("r2_quote_gt120_prop", 'd["quote_gt120"] & d["is_prop"]'),
    ("r2_quote_le2_side_no", 'd["quote_le2"] & (d["side"]=="no")'),
    ("r2_neg_week_mod3", '(d["week"] % 3)==0'),
    ("r2_neg_day_mod3", '(d["gdate"].dt.day % 3)==0'),
]

C_NEW = [
    ("r2_fs_implied_le17", 'd["f_implied"]<=17'),
    ("r2_fs_implied_le18", 'd["f_implied"]<=18'),
    ("r2_fs_implied_ge25", 'd["f_implied"]>=25'),
    ("r2_fs_implied_ge27", 'd["f_implied"]>=27'),
    ("r2_fs_implied_mid_19_22", '(d["f_implied"]>=19) & (d["f_implied"]<=22)'),
    ("r2_fs_implied_le18_QB", '(d["f_implied"]<=18) & (d["f_is_qb"]==1)'),
    ("r2_fs_implied_le18_RB", '(d["f_implied"]<=18) & (d["f_is_rb"]==1)'),
    ("r2_fs_implied_le18_WR", '(d["f_implied"]<=18) & (d["f_is_wr"]==1)'),
    ("r2_fs_implied_le18_TE", '(d["f_implied"]<=18) & (d["f_is_te"]==1)'),
    ("r2_fs_implied_ge25_QB", '(d["f_implied"]>=25) & (d["f_is_qb"]==1)'),
    ("r2_fs_implied_ge25_RB", '(d["f_implied"]>=25) & (d["f_is_rb"]==1)'),
    ("r2_fs_implied_ge25_WR", '(d["f_implied"]>=25) & (d["f_is_wr"]==1)'),
    ("r2_fs_implied_ge25_TE", '(d["f_implied"]>=25) & (d["f_is_te"]==1)'),
    ("r2_fs_implied_le18_side_NO", '(d["f_implied"]<=18) & (d["side"]=="NO")'),
    ("r2_fs_implied_ge25_side_NO", '(d["f_implied"]>=25) & (d["side"]=="NO")'),
    ("r2_fs_implied_le18_alt_ge2", '(d["f_implied"]<=18) & (d["alt_dist"]>=2)'),
    ("r2_fs_implied_ge25_alt_eq0", '(d["f_implied"]>=25) & (d["alt_dist"]==0)'),
    ("r2_fs_wind_ge10", 'd["f_wind"]>=10'),
    ("r2_fs_wind_ge15", 'd["f_wind"]>=15'),
    ("r2_fs_wind_le5", 'd["f_wind"]<=5'),
    ("r2_fs_wind_ge10_implied_ge22", '(d["f_wind"]>=10) & (d["f_implied"]>=22)'),
    ("r2_fs_wind_ge10_side_NO", '(d["f_wind"]>=10) & (d["side"]=="NO")'),
    ("r2_fs_wind_ge15_rush_yds", '(d["f_wind"]>=15) & (d["market"]=="player_rush_yds")'),
    ("r2_fs_wind_ge10_QB", '(d["f_wind"]>=10) & (d["f_is_qb"]==1)'),
    ("r2_fs_temp_le40", 'd["f_temp"]<=40'),
    ("r2_fs_temp_le32", 'd["f_temp"]<=32'),
    ("r2_fs_temp_ge70", 'd["f_temp"]>=70'),
    ("r2_fs_temp_le40_side_NO", '(d["f_temp"]<=40) & (d["side"]=="NO")'),
    ("r2_fs_temp_le40_rush_yds", '(d["f_temp"]<=40) & (d["market"]=="player_rush_yds")'),
    ("r2_fs_modal_le_m3", 'd["f_line_vs_modal"]<=-3'),
    ("r2_fs_modal_le0", 'd["f_line_vs_modal"]<=0'),
    ("r2_fs_modal_ge10", 'd["f_line_vs_modal"]>=10'),
    ("r2_fs_modal_ge20", 'd["f_line_vs_modal"]>=20'),
    ("r2_fs_modal_le_m3_side_NO", '(d["f_line_vs_modal"]<=-3) & (d["side"]=="NO")'),
    ("r2_fs_modal_ge10_side_NO", '(d["f_line_vs_modal"]>=10) & (d["side"]=="NO")'),
    ("r2_fs_modal_le0_rest_le5", '(d["f_line_vs_modal"]<=0) & (d["f_rest"]<=5)'),
    ("r2_fs_modal_ge20_rest_ge10", '(d["f_line_vs_modal"]>=20) & (d["f_rest"]>=10)'),
    ("r2_fs_modal_ge10_rec_yds", '(d["f_line_vs_modal"]>=10) & (d["market"]=="player_reception_yds")'),
    ("r2_fs_modal_le_m3_rec_yds", '(d["f_line_vs_modal"]<=-3) & (d["market"]=="player_reception_yds")'),
    ("r2_fs_ewm5_stat_ge_line", 'd["f_ewm5_stat"]>=d["line"]'),
    ("r2_fs_ewm5_stat_lt_line", 'd["f_ewm5_stat"]<d["line"]'),
    ("r2_fs_ewm5_stat_ge_line_rest_le5", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_rest"]<=5)'),
    ("r2_fs_ewm5_stat_ge_line_side_NO", '(d["f_ewm5_stat"]>=d["line"]) & (d["side"]=="NO")'),
    ("r2_fs_ewm5_stat_ge_line_alt_ge2", '(d["f_ewm5_stat"]>=d["line"]) & (d["alt_dist"]>=2)'),
    ("r2_fs_ewm5_stat_ge_line_implied_le18", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_implied"]<=18)'),
    ("r2_fs_ewm5_stat_ge_line_implied_ge25", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_implied"]>=25)'),
    ("r2_fs_ewm5_stat_ge_line_rush_yds", '(d["f_ewm5_stat"]>=d["line"]) & (d["market"]=="player_rush_yds")'),
    ("r2_fs_ewm5_stat_ge_line_receptions", '(d["f_ewm5_stat"]>=d["line"]) & (d["market"]=="player_receptions")'),
    ("r2_fs_ewm5_stat_ge_line_QB", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_is_qb"]==1)'),
    ("r2_fs_ewm5_usage_ge6_implied_ge25", '(d["f_ewm5_usage"]>=6) & (d["f_implied"]>=25)'),
    ("r2_fs_ewm5_usage_ge6_wind_ge10", '(d["f_ewm5_usage"]>=6) & (d["f_wind"]>=10)'),
    ("r2_fs_ewm5_usage_ge6_alt_ge2", '(d["f_ewm5_usage"]>=6) & (d["alt_dist"]>=2)'),
    ("r2_fs_ewm5_usage_ge6_rest_ge10", '(d["f_ewm5_usage"]>=6) & (d["f_rest"]>=10)'),
    ("r2_fs_route_ge50_implied_ge25", '(d["f_route"]>=0.5) & (d["f_implied"]>=25)'),
    ("r2_fs_route_ge50_wind_ge10", '(d["f_route"]>=0.5) & (d["f_wind"]>=10)'),
    ("r2_fs_route_ge50_alt_ge2", '(d["f_route"]>=0.5) & (d["alt_dist"]>=2)'),
    ("r2_fs_snap_ge80_implied_le18", '(d["f_snap"]>=0.8) & (d["f_implied"]<=18)'),
    ("r2_fs_snap_ge80_rest_ge10", '(d["f_snap"]>=0.8) & (d["f_rest"]>=10)'),
    ("r2_fs_tgt_ge20_implied_ge25", '(d["f_target_share"]>=0.20) & (d["f_implied"]>=25)'),
    ("r2_fs_wopr_ge5_implied_ge25", '(d["f_wopr"]>=0.5) & (d["f_implied"]>=25)'),
    ("r2_fs_tif_player_implied_le18", 'd["tif_player"] & (d["f_implied"]<=18)'),
    ("r2_fs_tif_player_implied_ge25", 'd["tif_player"] & (d["f_implied"]>=25)'),
    ("r2_fs_tif_player_alt_ge2", 'd["tif_player"] & (d["alt_dist"]>=2)'),
    ("r2_fs_tif_player_snap_ge80", 'd["tif_player"] & (d["f_snap"]>=0.8)'),
    ("r2_fs_tif_player_route_ge50", 'd["tif_player"] & (d["f_route"]>=0.5)'),
    ("r2_fs_tif_player_rec_yds", 'd["tif_player"] & (d["market"]=="player_reception_yds")'),
    ("r2_fs_rest_ge10_wind_ge10", '(d["f_rest"]>=10) & (d["f_wind"]>=10)'),
    ("r2_fs_rest_le5_temp_le40", '(d["f_rest"]<=5) & (d["f_temp"]<=40)'),
    ("r2_fs_rest_ge10_implied_ge25", '(d["f_rest"]>=10) & (d["f_implied"]>=25)'),
    ("r2_fs_rest_ge10_alt_ge2", '(d["f_rest"]>=10) & (d["alt_dist"]>=2)'),
    ("r2_fs_rest_eq7_implied_le18", '(d["f_rest"]==7) & (d["f_implied"]<=18)'),
    ("r2_fs_rest_le5_implied_le18", '(d["f_rest"]<=5) & (d["f_implied"]<=18)'),
    ("r2_fs_implied_ge25_side_YES", '(d["f_implied"]>=25) & (d["side"]=="YES")'),
    ("r2_fs_implied_le18_side_YES", '(d["f_implied"]<=18) & (d["side"]=="YES")'),
    ("r2_fs_wind_ge10_side_YES", '(d["f_wind"]>=10) & (d["side"]=="YES")'),
    ("r2_fs_ewm5_stat_ge_line_side_YES", '(d["f_ewm5_stat"]>=d["line"]) & (d["side"]=="YES")'),
    ("r2_neg_day_mod3", '(d["date"].dt.day % 3)==0'),
    ("r2_neg_month_mod3", '(d["date"].dt.month % 3)==0'),
]

D_NEW = [
    ("r2_fs_implied_le17", 'd["f_implied"]<=17'),
    ("r2_fs_implied_le18", 'd["f_implied"]<=18'),
    ("r2_fs_implied_ge25", 'd["f_implied"]>=25'),
    ("r2_fs_implied_ge27", 'd["f_implied"]>=27'),
    ("r2_fs_implied_le18_QB", '(d["f_implied"]<=18) & (d["f_is_qb"]==1)'),
    ("r2_fs_implied_le18_RB", '(d["f_implied"]<=18) & (d["f_is_rb"]==1)'),
    ("r2_fs_implied_le18_WR", '(d["f_implied"]<=18) & (d["f_is_wr"]==1)'),
    ("r2_fs_implied_le18_TE", '(d["f_implied"]<=18) & (d["f_is_te"]==1)'),
    ("r2_fs_implied_ge25_QB", '(d["f_implied"]>=25) & (d["f_is_qb"]==1)'),
    ("r2_fs_implied_ge25_RB", '(d["f_implied"]>=25) & (d["f_is_rb"]==1)'),
    ("r2_fs_implied_ge25_WR", '(d["f_implied"]>=25) & (d["f_is_wr"]==1)'),
    ("r2_fs_implied_ge25_TE", '(d["f_implied"]>=25) & (d["f_is_te"]==1)'),
    ("r2_fs_wind_ge10", 'd["f_wind"]>=10'),
    ("r2_fs_wind_ge15", 'd["f_wind"]>=15'),
    ("r2_fs_wind_ge10_side_NO", '(d["f_wind"]>=10) & (d["side"]=="NO")'),
    ("r2_fs_temp_le40", 'd["f_temp"]<=40'),
    ("r2_fs_temp_le40_side_NO", '(d["f_temp"]<=40) & (d["side"]=="NO")'),
    ("r2_fs_modal_le_m3", 'd["f_line_vs_modal"]<=-3'),
    ("r2_fs_modal_ge10", 'd["f_line_vs_modal"]>=10'),
    ("r2_fs_modal_le_m3_side_NO", '(d["f_line_vs_modal"]<=-3) & (d["side"]=="NO")'),
    ("r2_fs_ewm5_stat_ge_line", 'd["f_ewm5_stat"]>=d["line"]'),
    ("r2_fs_ewm5_stat_lt_line", 'd["f_ewm5_stat"]<d["line"]'),
    ("r2_fs_ewm5_stat_ge_line_side_NO", '(d["f_ewm5_stat"]>=d["line"]) & (d["side"]=="NO")'),
    ("r2_fs_tif_player_implied_le18", 'd["tif_player"] & (d["f_implied"]<=18)'),
    ("r2_fs_tif_player_implied_ge25", 'd["tif_player"] & (d["f_implied"]>=25)'),
    ("r2_neg_day_mod3", '(d["date"].dt.day % 3)==0'),
]


def build_fs():
    cols = ["leg_id", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "f_rest", "f_abs_spread",
            "f_implied", "f_wind", "f_temp", "f_spread", "f_total", "f_snap",
            "f_route", "f_target_share", "f_wopr", "f_is_qb", "f_is_rb",
            "f_is_wr", "f_is_te", "f_ewm5_usage", "f_ewm5_stat", "f_prior_miss",
            "f_n_prior", "f_line_vs_modal"]
    fs = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"),
                         filters=[("sport", "=", "NFL")], columns=cols)
    fs["game"] = fs["gid"].astype(str)
    fs["date"] = pd.to_datetime(fs["date"])
    fs["fold"] = fs["season"].map({"2023-24": 0, "2024-25": 1,
                                   "2025-26": 2}).astype(int)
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


def mask_hash(mask):
    b = mask.fillna(False).astype(bool).to_numpy()
    return hashlib.sha1(np.packbits(b).tobytes()).hexdigest()


def bootstrap_ci_games(sub, n_boot=500, seed=42):
    if len(sub) == 0:
        return (None, None)
    rng = np.random.default_rng(seed)
    y = (sub["hit"].to_numpy(dtype=float) -
         sub["price"].to_numpy(dtype=float))
    games = sub["game"].to_numpy()
    uniq = pd.unique(games)
    idx_by = {g: np.where(games == g)[0] for g in uniq}
    edges = []
    for _ in range(n_boot):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        vals = np.concatenate([y[idx_by[g]] for g in pick])
        edges.append(float(vals.mean()))
    return (round(float(np.percentile(edges, 2.5)), 4),
            round(float(np.percentile(edges, 97.5)), 4))


def main():
    t0 = time.time()
    df = load_2026()
    A = df[(df["source"] == "real_band") & (df["is_holdout"] == 0)].copy().reset_index(drop=True)
    HOLD = df[(df["source"] == "real_band") & (df["is_holdout"] == 1)].copy().reset_index(drop=True)
    B = df[df["source"] == "kalshi85_95"].copy().reset_index(drop=True)
    A["fold"] = disc.add_folds(A)
    B["fold"] = disc.add_folds(B)
    print("loaded", len(A), len(B), len(HOLD), f"{time.time()-t0:.1f}s", flush=True)

    def dedup(v):
        seen, out = set(), []
        for n, e in v:
            if e in seen:
                continue
            seen.add(e)
            out.append((n, e))
        return out

    A_NEW[:] = dedup(A_NEW)
    B_NEW[:] = dedup(B_NEW)
    C_NEW[:] = dedup(C_NEW)
    D_NEW[:] = dedup(D_NEW)

    def disc_eval(d, expr):
        return eval(expr, {"np": np, "pd": pd, "d": d}).fillna(False).astype(bool)

    # mask-hash dedup against R1 definitions on each universe
    prior_masks = defaultdict(set)
    for nm, ex in r1.A_NEW:
        prior_masks["A"].add(mask_hash(disc_eval(A, ex)))
    for nm, ex in r1.B_NEW:
        prior_masks["B"].add(mask_hash(disc_eval(B, ex)))
    skipped_prior = {"A": 0, "B": 0}
    A_use, B_use = [], []
    for nm, ex in A_NEW:
        h = mask_hash(disc_eval(A, ex))
        if h in prior_masks["A"]:
            skipped_prior["A"] += 1
            continue
        A_use.append((nm, ex))
    for nm, ex in B_NEW:
        h = mask_hash(disc_eval(B, ex))
        if h in prior_masks["B"]:
            skipped_prior["B"] += 1
            continue
        B_use.append((nm, ex))
    A_NEW[:] = A_use
    B_NEW[:] = B_use
    print("skipped identical-to-R1 masks", skipped_prior, flush=True)

    def run_ab(d, variants, family, universe):
        rows = []
        seen_hashes = {}
        for name, expr in variants:
            mask = disc_eval(d, expr)
            row = conservative_p(d, mask, name, family, universe)
            h = mask_hash(mask)
            row["mask_duplicate_in_r2"] = (h in seen_hashes)
            seen_hashes.setdefault(h, name)
            if row["n"] > 0 and not row["mask_duplicate_in_r2"]:
                stable, nv, det = disc.fold_stability(
                    d, mask, row["edge"] if np.isfinite(row["edge"]) else 0.0)
                row["fold_stable"] = stable
                row["folds"] = f"{nv}/3 valid"
                row["fold_detail"] = det
            rows.append(row)
        return pd.DataFrame(rows)

    la = run_ab(A, A_NEW, "A_real_band", "real_band")
    lb = run_ab(B, B_NEW, "B_kalshi85_95", "kalshi85_95")
    lab = pd.concat([la, lb], ignore_index=True)

    # flag non-empty rows identical to prior pass-0 or refill-1 results (same
    # n / hit / price / games -> same mask) so repeated tests are not counted.
    def sig_row(df):
        return (df["n"].astype(int).astype(str) + "|" +
                df["hit"].fillna(-1).round(6).astype(str) + "|" +
                df["price"].fillna(-1).round(6).astype(str) + "|" +
                df["games"].fillna(-1).astype(int).astype(str))

    prior_sig = {}
    for pth in [os.path.join(PRIOR0, "variant_ledger_real2026.csv"),
                os.path.join(PRIOR1, "variant_ledger_ab.csv")]:
        if os.path.exists(pth):
            pp = pd.read_csv(pth)
            pp = pp[pp["n"] > 0].copy()
            if len(pp):
                pp["sig"] = sig_row(pp)
                for s_, nm_ in zip(pp["sig"], pp["variant"].astype(str)):
                    prior_sig.setdefault(s_, nm_)
    lab["sig"] = sig_row(lab)
    lab["duplicate_of_prior"] = (lab["n"] > 0) & lab["sig"].isin(prior_sig)
    lab["dup_prior_match"] = lab["sig"].map(prior_sig).fillna("")
    lab["valid_new"] = ((lab["n"] > 0) & (~lab["duplicate_of_prior"]) &
                         (~lab["mask_duplicate_in_r2"]))
    for fam in ["A_real_band", "B_kalshi85_95"]:
        idx = (lab["family"] == fam) & lab["valid_new"]
        lab.loc[idx, "bh_q_family"] = disc.bh_qvalues(lab.loc[idx, "p_cons"].tolist())
    conf = lab["family"].isin(["A_real_band", "B_kalshi85_95"]) & lab["valid_new"]
    lab.loc[conf, "bh_q_combined"] = disc.bh_qvalues(lab.loc[conf, "p_cons"].tolist())
    M = int(conf.sum())
    lab.loc[conf, "bonf_threshold"] = ALPHA_BONF / M
    lab.loc[conf, "bonf_pass"] = lab.loc[conf, "p_cons"] <= (ALPHA_BONF / M)
    lab.to_csv(os.path.join(HERE, "variant_ledger_ab.csv"), index=False)
    la = lab[lab["family"] == "A_real_band"].reset_index(drop=True)
    lb = lab[lab["family"] == "B_kalshi85_95"].reset_index(drop=True)
    dup_prior_list = (lab[lab["duplicate_of_prior"]][
        ["family", "variant", "n", "hit", "price", "games", "dup_prior_match"]]
        .round(4).to_dict("records"))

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

    # freeze candidates: BH pass + top fold-stable |edge| per A/B (n>=15), cap 12/family
    cand = []
    for fam in ["A_real_band", "B_kalshi85_95"]:
        f = lab[(lab["family"] == fam) & (lab["n"] >= 15) &
                (lab["valid_new"])].copy()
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
                             negative_control=r["variant"].startswith("r2_neg_")))
    capped = []
    for fam in ["A_real_band", "B_kalshi85_95"]:
        fc = [c for c in cand if c["family"] == fam]
        bh = [c for c in fc if c["bh_q_family"] <= QUANT or c["bh_q_combined"] <= QUANT]
        rest = [c for c in fc if c not in bh]
        capped += bh + rest[:max(0, 12 - len(bh))]
    frozen = dict(family_M_new_confirmatory=M, bh_q=QUANT,
                  bonferroni_alpha=ALPHA_BONF / M if M else None,
                  candidates=capped)
    with open(os.path.join(HERE, "refill2_frozen_rules.json"), "w") as f:
        json.dump(frozen, f, indent=1, default=str)

    # score frozen new rules once on untouched holdout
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
    with open(os.path.join(HERE, "refill2_holdout_eval.json"), "w") as f:
        json.dump(ho, f, indent=1, default=str)

    # ---------------- red-team of R1 pass-1 candidates / ledgers ----------------
    r1ab = pd.read_csv(os.path.join(PRIOR1, "variant_ledger_ab.csv"))
    r1ho = json.load(open(os.path.join(PRIOR1, "refill1_holdout_eval.json")))
    r1_frozen = json.load(open(os.path.join(PRIOR1, "refill1_frozen_rules.json")))
    rt = dict(
        r1_variants_nonempty=int((r1ab["n"] > 0).sum()),
        r1_variants_defined=int(len(r1ab)),
        r1_bh_family_pass=int((r1ab["bh_q_family"] <= 0.10).sum()),
        r1_bh_combined_pass=int((r1ab["bh_q_combined"] <= 0.10).sum()),
        r1_bonf_pass=int(r1ab["bonf_pass"].fillna(False).sum()),
        r1_frozen_n=len(r1_frozen["candidates"]),
        r1_holdout_verdicts=r1ho["verdict_counts"],
        r1_holdout_n_dist=(pd.Series([c["holdout_n"] for c in r1ho["candidates"]])
                           .value_counts().sort_index().to_dict()),
        r1_holdout_games=r1ho["holdout_games"],
        r1_holdout_rows=r1ho["holdout_rows"],
    )
    # re-derive R1 top B/A cells on discovery and test single-game/date dominance
    r1_map = dict(r1.A_NEW + r1.B_NEW)
    r1_top = []
    for fam, d in [("B_kalshi85_95", B), ("A_real_band", A)]:
        f = r1ab[(r1ab["family"] == fam) & (r1ab["n"] >= 15) &
                 (r1ab["fold_stable"] == True)].copy()  # noqa: E712
        f["abs_edge"] = f["edge"].abs()
        for _, r in f.sort_values("abs_edge", ascending=False).head(8).iterrows():
            nm = r["variant"]
            if nm not in r1_map:
                continue
            mask = disc_eval(d, r1_map[nm])
            sub = d[mask]
            if len(sub) == 0:
                continue
            cyc = sub.groupby("date").agg(n=("hit", "size"),
                                           edge=("hit", lambda s: float(s.mean())))
            cyc["edge"] = sub.groupby("date").apply(
                lambda gg: float(gg["hit"].mean() - gg["price"].mean()))
            top_date_share = round(float(cyc["n"].max() / len(sub)), 4)
            # leave-one-game-out sign/range
            loo = []
            for gid in sub["game"].unique():
                s2 = sub[sub["game"] != gid]
                if len(s2) >= 5:
                    loo.append(float(s2["hit"].mean() - s2["price"].mean()))
            # leave-one-date-out range
            lodo = []
            for dt in sub["date"].unique():
                s2 = sub[sub["date"] != dt]
                if len(s2) >= 5:
                    lodo.append(float(s2["hit"].mean() - s2["price"].mean()))
            ci = bootstrap_ci_games(sub)
            r1_top.append(dict(
                family=fam, variant=nm, n=int(len(sub)),
                hit=round(float(sub["hit"].mean()), 4),
                price=round(float(sub["price"].mean()), 4),
                edge=round(float(sub["hit"].mean() - sub["price"].mean()), 4),
                games=int(sub["game"].nunique()),
                dates=int(sub["date"].nunique()),
                top_date_share=top_date_share,
                loo_game_edge_min=round(min(loo), 4) if loo else None,
                loo_game_edge_max=round(max(loo), 4) if loo else None,
                lodo_date_edge_min=round(min(lodo), 4) if lodo else None,
                lodo_date_edge_max=round(max(lodo), 4) if lodo else None,
                boot_ci95_game=[ci[0], ci[1]],
                same_sign_all_loo=(bool(all(x >= 0 for x in loo)) if
                                   float(sub["hit"].mean() - sub["price"].mean()) >= 0
                                   else bool(all(x < 0 for x in loo))) if loo else None,
                same_sign_all_lodo=(bool(all(x >= 0 for x in lodo)) if
                                    float(sub["hit"].mean() - sub["price"].mean()) >= 0
                                    else bool(all(x < 0 for x in lodo))) if lodo else None,
            ))
    rt["r1_top_sensitivity"] = r1_top

    # interaction vs parents for top R1 B cells (Passing/TIF and spread_le3/Passing)
    def edge_of(d, mask):
        s = d[mask]
        return (len(s), round(float(s["hit"].mean()), 4) if len(s) else None,
                round(float(s["price"].mean()), 4) if len(s) else None,
                round(float(s["hit"].mean() - s["price"].mean()), 4) if len(s) else None)
    inter = []
    for nm in ["r1_tif_Passing", "r1_tif_Game", "r1_spread_le3_Passing",
               "r1_spread_le3_side_yes", "r1_Rushing_spread_le3",
               "r1_total_le41_side_yes"]:
        if nm not in r1_map:
            continue
        inter.append(dict(variant=nm, universe="B",
                          rule=edge_of(B, disc_eval(B, r1_map[nm]))))
    # pair overlap among top B cells
    bnames = [x["variant"] for x in r1_top if x["family"] == "B_kalshi85_95"]
    masksB = {nm: disc_eval(B, r1_map[nm]) for nm in bnames if nm in r1_map}
    ov = []
    for i, a in enumerate(bnames):
        for b in bnames[i + 1:]:
            if a in masksB and b in masksB:
                ma, mb = masksB[a], masksB[b]
                u = int((ma | mb).sum())
                j = float((ma & mb).sum() / u) if u else 0.0
                ov.append(dict(a=a, b=b, overlap_n=int((ma & mb).sum()),
                               jaccard=round(j, 4)))
    rt["r1_b_top_pairs"] = inter
    rt["r1_b_top_overlap"] = ov

    # Replication check of R1 best B cells in A (same rule expr) and holdout
    rep = []
    for nm in ["r1_tif_Passing", "r1_tif_Rushing", "r1_spread_le3_Passing",
               "r1_Rushing_spread_le3", "r1_spread_le3_side_yes",
               "r1_total_le41_side_yes", "r1_tif_Game",
               "r1_tif"]:
        if nm not in r1_map:
            continue
        row = dict(variant=nm)
        for tag, d in [("A", A), ("B", B), ("HOLD", HOLD)]:
            n, h, p, e = edge_of(d, disc_eval(d, r1_map[nm]))
            row[tag] = dict(n=n, hit=h, price=p, edge=e)
        rep.append(row)
    rt["r1_best_cross_universe"] = rep

    with open(os.path.join(HERE, "redteam_r1_audit.json"), "w") as f:
        json.dump(rt, f, indent=1, default=str)

    # also audit fs R1 C top hits for single-date dominance
    r1c = pd.read_csv(os.path.join(PRIOR1, "variant_ledger_c.csv"))
    cdiag = []
    r1c_map = dict(r1.C_NEW)
    for _, r in r1c[r1c["n"] >= 15].sort_values("p_cons").head(8).iterrows():
        nm = r["variant"]
        if nm not in r1c_map:
            continue
        mask = disc_eval(fs_hi, r1c_map[nm])
        sub = fs_hi[mask]
        if len(sub) == 0:
            continue
        dts = sub.groupby(sub["date"].astype(str)).size()
        cdiag.append(dict(variant=nm, n=int(len(sub)),
                          hit=round(float(sub["hit"].mean()), 4),
                          price=round(float(sub["ask"].mean()), 4),
                          top_date_share=round(float(dts.max() / len(sub)), 4),
                          dates=int(sub["date"].nunique())))
    rt["r1_c_top_date_dominance"] = cdiag
    with open(os.path.join(HERE, "redteam_r1_audit.json"), "w") as f:
        json.dump(rt, f, indent=1, default=str)

    # ---------------- red-team of R2 new BH/Bonferroni candidate ----------------
    r2_expr = dict(A_NEW + B_NEW).get("r2_prior_hit_low_spread_ge7")
    r2rt = {}
    if r2_expr:
        for tag, d in [("A", A), ("B", B), ("HOLD", HOLD)]:
            mask = disc_eval(d, r2_expr)
            s = d[mask]
            if len(s) == 0:
                r2rt[tag] = dict(n=0)
                continue
            base = float(s["hit"].mean() - s["price"].mean())
            gg = s.groupby("game").apply(lambda x: pd.Series({
                "n": len(x), "hit": x["hit"].mean(),
                "price": x["price"].mean(),
                "edge": x["hit"].mean() - x["price"].mean()}))
            loo = []
            for gid in s["game"].unique():
                s2 = s[s["game"] != gid]
                if len(s2) >= 5:
                    loo.append(float(s2["hit"].mean() - s2["price"].mean()))
            lodo = []
            for dt in s["date"].unique():
                s2 = s[s["date"] != dt]
                if len(s2) >= 5:
                    lodo.append(float(s2["hit"].mean() - s2["price"].mean()))
            ci = bootstrap_ci_games(s)
            r2rt[tag] = dict(
                n=int(len(s)), hit=round(float(s["hit"].mean()), 4),
                price=round(float(s["price"].mean()), 4),
                edge=round(base, 4),
                games=int(s["game"].nunique()),
                dates=int(s["date"].nunique()),
                top_game_share=round(float(s["game"].value_counts().max() / len(s)), 4),
                top_date_share=round(float(s["date"].value_counts().max() / len(s)), 4),
                loo_game_edge=[round(min(loo), 4), round(max(loo), 4)] if loo else None,
                lodo_date_edge=[round(min(lodo), 4), round(max(lodo), 4)] if lodo else None,
                same_sign_all_loo=(bool(all((x >= 0) == (base >= 0) for x in loo))
                                   if loo else None),
                same_sign_all_lodo=(bool(all((x >= 0) == (base >= 0) for x in lodo))
                                    if lodo else None),
                boot_ci95_game=list(ci),
                price_band={str(k): dict(
                    n=int(len(v)), hit=round(float(v["hit"].mean()), 4),
                    price=round(float(v["price"].mean()), 4),
                    edge=round(float(v["hit"].mean() - v["price"].mean()), 4))
                    for k, v in s.groupby("price_band")},
                family={str(k): dict(
                    n=int(len(v)), hit=round(float(v["hit"].mean()), 4),
                    price=round(float(v["price"].mean()), 4),
                    edge=round(float(v["hit"].mean() - v["price"].mean()), 4))
                    for k, v in s.groupby("stat_family2")},
                per_game={str(k): dict(
                    n=int(v["n"]), hit=round(float(v["hit"]), 3),
                    price=round(float(v["price"]), 3),
                    edge=round(float(v["edge"]), 3))
                    for k, v in gg.iterrows()},
            )
        for tag, d in [("A", A), ("B", B)]:
            parents = {}
            for label, m in [
                ("prior_low", d["prior_hit"] < 0.85),
                ("spread_ge7", d["spread_ge7"]),
                ("prior_low_and_ge7", disc_eval(d, r2_expr)),
                ("prior_low_and_ge7_prop", disc_eval(d, r2_expr) & d["is_prop"]),
                ("prior_low_and_ge7_side_no", disc_eval(d, r2_expr) & (d["side"] == "no")),
            ]:
                s = d[m.fillna(False)]
                parents[label] = dict(
                    n=int(len(s)),
                    hit=round(float(s["hit"].mean()), 4) if len(s) else None,
                    price=round(float(s["price"].mean()), 4) if len(s) else None,
                    edge=round(float(s["hit"].mean() - s["price"].mean()), 4) if len(s) else None,
                    games=int(s["game"].nunique()) if len(s) else 0)
            r2rt[tag + "_parents"] = parents
    with open(os.path.join(HERE, "redteam_r2_audit.json"), "w") as f:
        json.dump(r2rt, f, indent=1, default=str)

    # ---------------- summary ----------------
    def brief(f, col="edge", k=12):
        f = f[f["valid_new"]].copy()
        f["abs_edge"] = f[col].abs()
        out = []
        for _, r in f.sort_values("abs_edge", ascending=False).head(k).iterrows():
            d = dict(variant=r["variant"], n=int(r["n"]),
                     hit=round(float(r["hit"]), 4),
                     price=round(float(r["price"]), 4),
                     edge=round(float(r[col]), 4),
                     games=int(r["games"]), dates=int(r["dates"]),
                     p_cons=round(float(r["p_cons"]), 4) if pd.notna(r["p_cons"]) else None,
                     bh_q_family=round(float(r["bh_q_family"]), 4) if "bh_q_family" in r and pd.notna(r["bh_q_family"]) else None,
                     fold_stable=bool(r["fold_stable"]),
                     fold_detail=r["fold_detail"])
            out.append(d)
        return out

    def top_fs(led, k=12):
        f = led[led["n"] >= 15].copy()
        if f.empty:
            return []
        f["abs_edge"] = f["edge_vs_comp"].abs()
        out = []
        for _, r in f.sort_values("abs_edge", ascending=False).head(k).iterrows():
            out.append(dict(variant=r["variant"], n=int(r["n"]),
                            hit=round(float(r["hit"]), 4),
                            price=round(float(r["price"]), 4),
                            edge_vs_comp=round(float(r["edge_vs_comp"]), 4),
                            games=int(r["games"]), dates=int(r["dates"]),
                            p_cons=round(float(r["p_cons"]), 4),
                            bh_q_family=round(float(r["bh_q_family"]), 4),
                            fold_stable=bool(r["fold_stable"]),
                            fold_detail=r["fold_detail"]))
        return out

    summary = dict(
        script="gb200_031_r2_refill2.py",
        universes=dict(
            A_real_band_discovery=dict(
                n=int(len(A)), hit=round(float(A["hit"].mean()), 4),
                price=round(float(A["price"].mean()), 4),
                games=int(A["game"].nunique()),
                dates=int(A["date"].nunique())),
            B_kalshi85_95=dict(
                n=int(len(B)), hit=round(float(B["hit"].mean()), 4),
                price=round(float(B["price"].mean()), 4),
                games=int(B["game"].nunique()),
                dates=int(B["date"].nunique())),
            HOLD=ho["holdout_baseline"],
            C_fs_hi=dict(n=int(len(fs_hi)),
                         hit=round(float(fs_hi["hit"].mean()), 4),
                         price=round(float(fs_hi["ask"].mean()), 4),
                         games=int(fs_hi["game"].nunique())),
            D_fs_all=dict(n=int(len(fs)), hit=round(float(fs["hit"].mean()), 4)),
        ),
        new_variant_counts=dict(
            A_defined=len(A_NEW), A_nonempty=int((la["n"] > 0).sum()),
            A_unique_new=int(la["valid_new"].sum()),
            B_defined=len(B_NEW), B_nonempty=int((lb["n"] > 0).sum()),
            B_unique_new=int(lb["valid_new"].sum()),
            C_defined=len(C_NEW), C_nonempty=int((lc["n"] > 0).sum()),
            D_defined=len(D_NEW), D_nonempty=int((ld["n"] > 0).sum()),
            total_defined=len(A_NEW) + len(B_NEW) + len(C_NEW) + len(D_NEW),
            total_nonempty=int((la["n"] > 0).sum() + (lb["n"] > 0).sum() +
                               (lc["n"] > 0).sum() + (ld["n"] > 0).sum()),
            total_unique_new=int(la["valid_new"].sum() + lb["valid_new"].sum() +
                                 (lc["n"] > 0).sum() + (ld["n"] > 0).sum()),
            skipped_identical_to_r1=skipped_prior,
            r2_duplicate_masks=int(lab["mask_duplicate_in_r2"].sum()),
            duplicate_of_prior_nonempty=int(lab["duplicate_of_prior"].sum()),
            duplicate_of_prior_variants=dup_prior_list,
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
        bonf_threshold=ALPHA_BONF / M if M else None,
        top_A=brief(la, "edge", 15),
        top_B=brief(lb, "edge", 15),
        top_C=top_fs(lc, 15),
        top_D=top_fs(ld, 10),
        frozen_n=len(capped),
        holdout_verdict_counts=vc,
        redteam_r1={k: rt[k] for k in [
            "r1_variants_nonempty", "r1_variants_defined", "r1_bh_family_pass",
            "r1_bh_combined_pass", "r1_bonf_pass", "r1_frozen_n",
            "r1_holdout_verdicts", "r1_holdout_n_dist", "r1_holdout_games"]},
        redteam_r2_candidate=r2rt,
    )
    with open(os.path.join(HERE, "refill2_summary.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)

    # append one summary line to study multiple-testing ledger
    rec = {
        "recorded_pt": time.strftime("%Y-%m-%d %H:%M"),
        "lane": "freebuff", "key": "GB200-031-R2_refill2",
        "theme": "G_minutes_rest", "sport": "NFL", "refill_pass": 2,
        "variants_logged": summary["new_variant_counts"]["total_defined"],
        "variants_evaluated": summary["new_variant_counts"]["total_nonempty"],
        "variant_breakdown": summary["new_variant_counts"],
        "bh_pass_q10": summary["bh_pass"],
        "bonf_pass": summary["bh_pass"]["bonf"],
        "holdout_verdicts": vc,
        "redteam_r1": summary["redteam_r1"],
    }
    led_path = os.path.join(ROOT, "research", "gb200_zero_miss",
                            "multiple_testing_ledger_gb200.jsonl")
    lines = []
    if os.path.exists(led_path):
        with open(led_path, "r") as f:
            for ln in f:
                if "GB200-031-R2_refill2" in ln:
                    continue
                lines.append(ln if ln.endswith("\n") else ln + "\n")
    lines.append(json.dumps(rec, default=str) + "\n")
    with open(led_path, "w") as f:
        f.writelines(lines)

    print("A/B new nonempty",
          summary["new_variant_counts"]["A_nonempty"],
          summary["new_variant_counts"]["B_nonempty"],
          "C/D", summary["new_variant_counts"]["C_nonempty"],
          summary["new_variant_counts"]["D_nonempty"])
    print("BH pass:", summary["bh_pass"])
    print("frozen", len(capped), "holdout verdicts", vc)
    print("R1 redteam:", summary["redteam_r1"])
    print("TOP A:")
    print(pd.DataFrame(summary["top_A"])[
        ["variant", "n", "hit", "price", "edge", "games", "bh_q_family",
         "fold_stable"]].head(10).to_string(index=False))
    print("TOP B:")
    print(pd.DataFrame(summary["top_B"])[
        ["variant", "n", "hit", "price", "edge", "games", "bh_q_family",
         "fold_stable"]].head(10).to_string(index=False))
    print("TOP C:")
    print(pd.DataFrame(summary["top_C"])[
        ["variant", "n", "hit", "price", "edge_vs_comp", "games", "p_cons",
         "bh_q_family", "fold_stable"]].head(10).to_string(index=False))
    print("HOLDOUT cands:")
    if hrows:
        print(pd.DataFrame(hrows)[
            ["family", "variant", "discovery_n", "discovery_hit", "discovery_price",
             "fold_stable", "holdout_n", "holdout_hit", "holdout_price", "verdict"]]
              .to_string(index=False))
    print(f"done {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
