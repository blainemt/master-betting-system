"""GB200-031-R3 refill pass 3 — NFL G_minutes_rest NEW variants + red-team.

Research only.  Reads derived extracts read-only; never opens/writes databases.
Writes only under research/freebuff_runs/00_FBQ-GB200-031-R3_work/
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
PRIOR2 = os.path.join(ROOT, "research", "freebuff_runs",
                      "00_FBQ-GB200-031-R2_work")
HERE = os.path.join(ROOT, "research", "freebuff_runs",
                    "00_FBQ-GB200-031-R3_work")
os.makedirs(HERE, exist_ok=True)
sys.path.insert(0, PRIOR0)
sys.path.insert(0, PRIOR1)
sys.path.insert(0, PRIOR2)
import gb200_031_discovery as disc  # noqa: E402
import gb200_031_r1_refill1 as r1  # noqa: E402
import gb200_031_r2_refill2 as r2  # noqa: E402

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


def add_venue_form_features(df):
    """New pregame-knowable 2026 venue/context and trailing team-form features.

    All trailing form uses strictly earlier game dates (scores of completed
    games only). Venue roof/neutral/division/surface/gametime are known before
    kickoff and are not post-game outcomes.
    """
    g = pd.read_csv(
        os.path.join(ROOT, "data", "raw", "nfl_games.csv"),
        usecols=["season", "game_type", "week", "gameday", "gametime",
                 "away_team", "home_team", "away_score", "home_score",
                 "location", "div_game", "roof", "surface"],
        low_memory=False,
    )
    g26 = g[(g.season == 2026) & (g.game_type == "REG")].copy()
    g26["gameday"] = pd.to_datetime(g26["gameday"])
    g26["gt"] = g26["gametime"].astype(str).str[:5]

    def kick_bin(gt):
        try:
            hh, mm = int(gt[:2]), int(gt[3:5])
            m = hh * 60 + mm
        except Exception:
            return "other"
        if m <= 13 * 60 + 10:
            return "early"
        if m <= 18 * 60:
            return "late"
        return "night"

    g26["kick_bin"] = g26["gt"].map(kick_bin)
    g26["indoor"] = g26["roof"].astype(str).isin(["dome", "closed"])
    g26["neutral_site"] = g26["location"].astype(str) == "Neutral"
    g26["div_game"] = g26["div_game"].fillna(0).astype(int) == 1
    g26["grass"] = g26["surface"].astype(str).str.lower() == "grass"

    # team-game records with strictly-prior trailing form
    recs = {}
    team_rows = defaultdict(list)
    for _, r in g26.iterrows():
        dt = r["gameday"]
        a, h = str(r["away_team"]), str(r["home_team"])
        asc, hsc = r["away_score"], r["home_score"]
        for tm, opp, is_home, sf, sa in [
            (h, a, True, hsc, asc), (a, h, False, asc, hsc)
        ]:
            team_rows[tm].append(dict(
                dt=dt, is_home=is_home, sf=sf, sa=sa,
                indoor=bool(r["indoor"]), neutral=bool(r["neutral_site"]),
                div=bool(r["div_game"]), grass=bool(r["grass"]),
                kick=r["kick_bin"],
            ))
    for tm, rows in team_rows.items():
        rows = sorted(rows, key=lambda x: x["dt"])
        prior_margins = []
        prior_totals = []
        prior_off = []
        prior_def = []
        for x in rows:
            dt = x["dt"]
            pm = prior_margins[-1] if prior_margins else np.nan
            ws = 0
            for m in reversed(prior_margins):
                if m > 0:
                    ws += 1
                else:
                    break
            ls = 0
            for m in reversed(prior_margins):
                if m < 0:
                    ls += 1
                else:
                    break
            last3 = prior_totals[-3:]
            recs[(tm, dt)] = dict(
                indoor=x["indoor"], neutral_site=x["neutral"], div_game=x["div"],
                grass=x["grass"], kick_bin=x["kick"],
                prev_margin=pm,
                prev_blowout=(abs(pm) >= 14) if pd.notna(pm) else False,
                prev_blowout_win=(pm >= 14) if pd.notna(pm) else False,
                prev_blowout_loss=(pm <= -14) if pd.notna(pm) else False,
                prev_loss=(pm < 0) if pd.notna(pm) else False,
                prev_win=(pm > 0) if pd.notna(pm) else False,
                win_streak=ws, loss_streak=ls,
                prior3_total=float(np.mean(last3)) if last3 else np.nan,
                prior3_off=float(np.mean(prior_off[-3:])) if prior_off else np.nan,
                prior3_def=float(np.mean(prior_def[-3:])) if prior_def else np.nan,
            )
            # append this game's outcome AFTER computing strictly-prior form
            if pd.notna(x["sf"]) and pd.notna(x["sa"]):
                prior_margins.append(float(x["sf"] - x["sa"]))
                prior_totals.append(float(x["sf"] + x["sa"]))
                prior_off.append(float(x["sf"]))
                prior_def.append(float(x["sa"]))

    df["gdate2"] = pd.to_datetime(df["gdate"])
    n = len(df)
    cols_bool = ["indoor", "neutral_site", "div_game", "grass", "prev_blowout",
                 "prev_blowout_win", "prev_blowout_loss", "prev_loss", "prev_win"]
    arr = {c: np.zeros(n, dtype=bool) for c in cols_bool}
    arr["win_streak"] = np.zeros(n)
    arr["loss_streak"] = np.zeros(n)
    for c in ["prior3_total", "prior3_off", "prior3_def"]:
        arr[c] = np.full(n, np.nan)
    arr["kick_early"] = np.zeros(n, dtype=bool)
    arr["kick_late"] = np.zeros(n, dtype=bool)
    arr["kick_night"] = np.zeros(n, dtype=bool)
    teams = df["team"].astype(str).to_numpy()
    dates = df["gdate2"].to_numpy()
    for i in range(n):
        rec = recs.get((teams[i], dates[i]))
        if rec is None:
            continue
        for c in cols_bool:
            arr[c][i] = bool(rec[c])
        arr["win_streak"][i] = float(rec["win_streak"])
        arr["loss_streak"][i] = float(rec["loss_streak"])
        for c in ["prior3_total", "prior3_off", "prior3_def"]:
            arr[c][i] = rec[c]
        arr["kick_early"][i] = rec["kick_bin"] == "early"
        arr["kick_late"][i] = rec["kick_bin"] == "late"
        arr["kick_night"][i] = rec["kick_bin"] == "night"
    for c, v in arr.items():
        df[c] = v
    return df


def add_player_density_2026(df):
    """Player-level recent game density from strictly earlier pre-holdout dates."""
    h = df[(df["is_holdout"] == 0) & df["player_code"].notna()].copy()
    h["gdate"] = pd.to_datetime(h["gdate"])
    pd_dates = h[["player_code", "gdate"]].drop_duplicates()
    pd_dates = pd_dates.sort_values(["player_code", "gdate"])
    maps_tif, maps_dense, maps_ng = {}, {}, {}
    for pk, grp in pd_dates.groupby("player_code", sort=False):
        ds = grp["gdate"].to_numpy()
        for i, dt in enumerate(ds):
            prior = ds[:i]
            c12 = int(np.sum((dt - prior) <= np.timedelta64(12, "D")))
            c14 = int(np.sum((dt - prior) <= np.timedelta64(14, "D")))
            maps_tif[(pk, dt)] = c12 >= 2
            maps_dense[(pk, dt)] = c14 >= 2
            maps_ng[(pk, dt)] = len(prior)
    df["gdate2"] = pd.to_datetime(df["gdate"])
    ptif, pdense, png = [], [], []
    for pk, dt in zip(df["player_code"], df["gdate2"]):
        if pd.isna(pk) or pd.isna(dt):
            ptif.append(False); pdense.append(False); png.append(np.nan)
        else:
            ptif.append(bool(maps_tif.get((pk, dt), False)))
            pdense.append(bool(maps_dense.get((pk, dt), False)))
            png.append(maps_ng.get((pk, dt), np.nan))
    df["player_tif"] = ptif
    df["player_dense14"] = pdense
    df["player_prior_games_density"] = png
    return df


# ---------------- NEW variants (r3_ prefix; new feature families only) ----------
CORE_NEW = [
    # venue / context (pregame-known from 2026 schedule)
    ("r3_indoor", 'd["indoor"]'),
    ("r3_neutral", 'd["neutral_site"]'),
    ("r3_div_game", 'd["div_game"]'),
    ("r3_grass", 'd["grass"]'),
    ("r3_kick_early", 'd["kick_early"]'),
    ("r3_kick_late", 'd["kick_late"]'),
    ("r3_kick_night", 'd["kick_night"]'),
    ("r3_short_rest_indoor", 'd["short_rest"] & d["indoor"]'),
    ("r3_tif_indoor", 'd["three_in_four"] & d["indoor"]'),
    ("r3_short_rest_div", 'd["short_rest"] & d["div_game"]'),
    ("r3_tif_div", 'd["three_in_four"] & d["div_game"]'),
    ("r3_road2_short_rest", 'd["road2"] & d["short_rest"]'),
    ("r3_indoor_prop", 'd["indoor"] & d["is_prop"]'),
    ("r3_indoor_Receiving", 'd["indoor"] & (d["stat_family2"]=="Receiving")'),
    ("r3_indoor_Rushing", 'd["indoor"] & (d["stat_family2"]=="Rushing")'),
    ("r3_indoor_Passing", 'd["indoor"] & (d["stat_family2"]=="Passing")'),
    ("r3_neutral_prop", 'd["neutral_site"] & d["is_prop"]'),
    ("r3_div_prop", 'd["div_game"] & d["is_prop"]'),
    ("r3_div_total_ge47", 'd["div_game"] & d["total_ge47"]'),
    ("r3_div_spread_le3", 'd["div_game"] & d["spread_le3"]'),
    ("r3_grass_prop", 'd["grass"] & d["is_prop"]'),
    ("r3_grass_short_rest", 'd["grass"] & d["short_rest"]'),
    # trailing team form from strictly prior 2026 games
    ("r3_prev_blowout", 'd["prev_blowout"]'),
    ("r3_prev_blowout_loss", 'd["prev_blowout_loss"]'),
    ("r3_prev_blowout_win", 'd["prev_blowout_win"]'),
    ("r3_prev_loss", 'd["prev_loss"]'),
    ("r3_prev_win", 'd["prev_win"]'),
    ("r3_win_streak_ge2", 'd["win_streak"]>=2'),
    ("r3_loss_streak_ge2", 'd["loss_streak"]>=2'),
    ("r3_pace_hi", 'd["prior3_total"]>=47'),
    ("r3_pace_lo", 'd["prior3_total"]<=41'),
    ("r3_off_hot", 'd["prior3_off"]>=24'),
    ("r3_off_cold", 'd["prior3_off"]<=17'),
    ("r3_def_hot", 'd["prior3_def"]<=17'),
    ("r3_def_cold", 'd["prior3_def"]>=26'),
    ("r3_prev_blowout_prop", 'd["prev_blowout"] & d["is_prop"]'),
    ("r3_prev_blowout_Receiving", 'd["prev_blowout"] & (d["stat_family2"]=="Receiving")'),
    ("r3_prev_blowout_Rushing", 'd["prev_blowout"] & (d["stat_family2"]=="Rushing")'),
    ("r3_prev_blowout_Passing", 'd["prev_blowout"] & (d["stat_family2"]=="Passing")'),
    ("r3_prev_blowout_loss_prop", 'd["prev_blowout_loss"] & d["is_prop"]'),
    ("r3_pace_hi_prop", '(d["prior3_total"]>=47) & d["is_prop"]'),
    ("r3_pace_lo_prop", '(d["prior3_total"]<=41) & d["is_prop"]'),
    ("r3_pace_hi_side_no", '(d["prior3_total"]>=47) & (d["side"]=="no")'),
    ("r3_pace_lo_side_yes", '(d["prior3_total"]<=41) & (d["side"]=="yes")'),
    ("r3_off_hot_Passing", '(d["prior3_off"]>=24) & (d["stat_family2"]=="Passing")'),
    ("r3_off_hot_Receiving", '(d["prior3_off"]>=24) & (d["stat_family2"]=="Receiving")'),
    ("r3_off_hot_Rushing", '(d["prior3_off"]>=24) & (d["stat_family2"]=="Rushing")'),
    ("r3_off_cold_Rushing", '(d["prior3_off"]<=17) & (d["stat_family2"]=="Rushing")'),
    ("r3_off_cold_Receiving", '(d["prior3_off"]<=17) & (d["stat_family2"]=="Receiving")'),
    ("r3_def_hot_Rushing", '(d["prior3_def"]<=17) & (d["stat_family2"]=="Rushing")'),
    ("r3_def_hot_Receiving", '(d["prior3_def"]<=17) & (d["stat_family2"]=="Receiving")'),
    ("r3_def_hot_Passing", '(d["prior3_def"]<=17) & (d["stat_family2"]=="Passing")'),
    ("r3_prev_loss_fav", 'd["prev_loss"] & d["team_fav"]'),
    ("r3_win_streak_ge2_prop", '(d["win_streak"]>=2) & d["is_prop"]'),
    ("r3_prev_blowout_tif", 'd["prev_blowout"] & d["three_in_four"]'),
    ("r3_prev_blowout_short_rest", 'd["prev_blowout"] & d["short_rest"]'),
    # player-level recent density (strictly prior dates)
    ("r3_player_tif", 'd["player_tif"]'),
    ("r3_player_dense14", 'd["player_dense14"]'),
    ("r3_player_games_ge3", 'd["prior_games"]>=3'),
    ("r3_player_games_le1", 'd["prior_games"]<=1'),
    ("r3_player_tif_prop", 'd["player_tif"] & d["is_prop"]'),
    ("r3_player_tif_Receiving", 'd["player_tif"] & (d["stat_family2"]=="Receiving")'),
    ("r3_player_tif_Rushing", 'd["player_tif"] & (d["stat_family2"]=="Rushing")'),
    ("r3_player_tif_Passing", 'd["player_tif"] & (d["stat_family2"]=="Passing")'),
    ("r3_player_dense14_short_rest", 'd["player_dense14"] & d["short_rest"]'),
    ("r3_player_tif_short_rest", 'd["player_tif"] & d["short_rest"]'),
    ("r3_player_tif_side_no", 'd["player_tif"] & (d["side"]=="no")'),
    ("r3_player_games_le1_prop", '(d["prior_games"]<=1) & d["is_prop"]'),
    ("r3_player_games_ge3_spread_ge7", '(d["prior_games"]>=3) & d["spread_ge7"]'),
    # refinements of R2 BH/Bonferroni candidate (new masks)
    ("r3_prior_low_spread_ge10", '(d["prior_hit"]<0.85) & (d["abs_spread"]>=10)'),
    ("r3_prior_low80_spread_ge7", '(d["prior_hit"]<0.80) & d["spread_ge7"]'),
    ("r3_prior_low_spread_ge7_side_no", '(d["prior_hit"]<0.85) & d["spread_ge7"] & (d["side"]=="no")'),
    ("r3_prior_low_spread_ge7_price90_95", '(d["prior_hit"]<0.85) & d["spread_ge7"] & (d["price"]>=0.90)'),
    ("r3_prior_low_spread_ge7_Receiving", '(d["prior_hit"]<0.85) & d["spread_ge7"] & (d["stat_family2"]=="Receiving")'),
    ("r3_prior_low_spread_ge7_short_rest", '(d["prior_hit"]<0.85) & d["spread_ge7"] & d["short_rest"]'),
    ("r3_prior_low_tif", '(d["prior_hit"]<0.85) & d["three_in_four"]'),
    ("r3_prior_high_spread_ge10", '(d["prior_hit"]>=0.95) & (d["abs_spread"]>=10)'),
    # price / side
    ("r3_price90_95_side_yes", '(d["price"]>=0.90) & (d["side"]=="yes")'),
    ("r3_price85_90_side_no", '(d["price"]>=0.85) & (d["price"]<0.90) & (d["side"]=="no")'),
    # negative controls
    ("r3_neg_game_hash_mod3", 'd["game"].map(lambda s: sum(ord(c) for c in str(s))%3==0)'),
    ("r3_neg_week_mod4", '(d["week"] % 4)==0'),
]

A_EXTRA = [
    ("r3_lead_6_12", '(d["lead_h"]>6) & (d["lead_h"]<=12)'),
    ("r3_lead_ge24", 'd["lead_h"]>=24'),
    ("r3_lead_le1_prop", 'd["lead_le1"] & d["is_prop"]'),
    ("r3_lead_ge12_prop_no", 'd["lead_ge12"] & d["is_prop"] & (d["side"]=="no")'),
    ("r3_lead_ge12_tif", 'd["lead_ge12"] & d["three_in_four"]'),
    ("r3_cal_p_ge_price05", '(d["cal_p"]-d["price"])>=0.05'),
    ("r3_model_p_ge_price02", '(d["model_p"]-d["price"])>=0.02'),
    ("r3_injury_active_Receiving", 'd["injury_active"] & (d["stat_family2"]=="Receiving")'),
    ("r3_protected_side_yes", '(d["prot"]==True) & (d["side"]=="yes")'),
    ("r3_live_spread_le3", '(d["live"]==True) & d["spread_le3"]'),
    ("r3_live_side_yes", '(d["live"]==True) & (d["side"]=="yes")'),
]

B_EXTRA = [
    ("r3_quote_le1", 'd["quote_minutes"]<=1'),
    ("r3_quote_15_60", '(d["quote_minutes"]>15) & (d["quote_minutes"]<=60)'),
    ("r3_quote_60_120", '(d["quote_minutes"]>60) & (d["quote_minutes"]<=120)'),
    ("r3_quote_le120", 'd["quote_minutes"]<=120'),
    ("r3_quote_le1_short_rest", '(d["quote_minutes"]<=1) & d["short_rest"]'),
    ("r3_quote_15_60_prop", '(d["quote_minutes"]>15) & (d["quote_minutes"]<=60) & d["is_prop"]'),
    ("r3_quote_60_120_prop", '(d["quote_minutes"]>60) & (d["quote_minutes"]<=120) & d["is_prop"]'),
    ("r3_quote_le1_side_no", '(d["quote_minutes"]<=1) & (d["side"]=="no")'),
    ("r3_quote_le120_Receiving", '(d["quote_minutes"]<=120) & (d["stat_family2"]=="Receiving")'),
    ("r3_quote_le1_indoor", '(d["quote_minutes"]<=1) & d["indoor"]'),
]

C_NEW = [
    # role / usage / rest / spread / weather combos (new)
    ("r3_fs_snap_ge80_spread_ge7", '(d["f_snap"]>=0.80) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_snap_ge80_spread_le3", '(d["f_snap"]>=0.80) & (d["f_abs_spread"]<=3)'),
    ("r3_fs_snap_ge80_side_NO", '(d["f_snap"]>=0.80) & (d["side"]=="NO")'),
    ("r3_fs_route_ge50_rest_le5", '(d["f_route"]>=0.50) & (d["f_rest"]<=5)'),
    ("r3_fs_route_ge50_abs_spread_ge7", '(d["f_route"]>=0.50) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_route_ge50_total_le40", '(d["f_route"]>=0.50) & (d["f_total"]<=40)'),
    ("r3_fs_route_ge45_wind_ge13", '(d["f_route"]>=0.45) & (d["f_wind"]>=13)'),
    ("r3_fs_route_ge50_temp_le42", '(d["f_route"]>=0.50) & (d["f_temp"]<=42)'),
    ("r3_fs_target_ge22_rest_le5", '(d["f_target_share"]>=0.22) & (d["f_rest"]<=5)'),
    ("r3_fs_target_ge22_implied_le17", '(d["f_target_share"]>=0.22) & (d["f_implied"]<=17)'),
    ("r3_fs_target_ge22_abs_spread_ge7", '(d["f_target_share"]>=0.22) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_wopr_ge60_rest_le5", '(d["f_wopr"]>=0.60) & (d["f_rest"]<=5)'),
    ("r3_fs_wopr_ge60_implied_le17", '(d["f_wopr"]>=0.60) & (d["f_implied"]<=17)'),
    ("r3_fs_wopr_ge60_wind_ge13", '(d["f_wopr"]>=0.60) & (d["f_wind"]>=13)'),
    ("r3_fs_wopr_ge60_abs_spread_ge10", '(d["f_wopr"]>=0.60) & (d["f_abs_spread"]>=10)'),
    ("r3_fs_usage_ge8_rest_le5", '(d["f_ewm5_usage"]>=8) & (d["f_rest"]<=5)'),
    ("r3_fs_usage_ge8_abs_spread_ge10", '(d["f_ewm5_usage"]>=8) & (d["f_abs_spread"]>=10)'),
    ("r3_fs_usage_ge8_implied_ge25", '(d["f_ewm5_usage"]>=8) & (d["f_implied"]>=25)'),
    ("r3_fs_usage_ge8_wind_ge13", '(d["f_ewm5_usage"]>=8) & (d["f_wind"]>=13)'),
    ("r3_fs_wind_ge13_RB", '(d["f_wind"]>=13) & (d["f_is_rb"]==1)'),
    ("r3_fs_wind_ge13_WR", '(d["f_wind"]>=13) & (d["f_is_wr"]==1)'),
    ("r3_fs_wind_ge13_TE", '(d["f_wind"]>=13) & (d["f_is_te"]==1)'),
    ("r3_fs_wind_ge13_rush_yds", '(d["f_wind"]>=13) & (d["market"]=="player_rush_yds")'),
    ("r3_fs_temp_le42_RB", '(d["f_temp"]<=42) & (d["f_is_rb"]==1)'),
    ("r3_fs_temp_le42_WR", '(d["f_temp"]<=42) & (d["f_is_wr"]==1)'),
    ("r3_fs_temp_le42_rec_yds", '(d["f_temp"]<=42) & (d["market"]=="player_reception_yds")'),
    ("r3_fs_implied_le17_RB", '(d["f_implied"]<=17) & (d["f_is_rb"]==1)'),
    ("r3_fs_implied_le17_TE", '(d["f_implied"]<=17) & (d["f_is_te"]==1)'),
    ("r3_fs_implied_le17_WR", '(d["f_implied"]<=17) & (d["f_is_wr"]==1)'),
    ("r3_fs_implied_le17_route_ge50", '(d["f_implied"]<=17) & (d["f_route"]>=0.50)'),
    ("r3_fs_implied_ge25_route_ge50", '(d["f_implied"]>=25) & (d["f_route"]>=0.50)'),
    ("r3_fs_implied_ge25_snap_ge80", '(d["f_implied"]>=25) & (d["f_snap"]>=0.80)'),
    ("r3_fs_implied_ge25_wopr_ge60", '(d["f_implied"]>=25) & (d["f_wopr"]>=0.60)'),
    ("r3_fs_abs_spread_ge10_RB", '(d["f_abs_spread"]>=10) & (d["f_is_rb"]==1)'),
    ("r3_fs_abs_spread_ge10_WR", '(d["f_abs_spread"]>=10) & (d["f_is_wr"]==1)'),
    ("r3_fs_abs_spread_ge10_TE", '(d["f_abs_spread"]>=10) & (d["f_is_te"]==1)'),
    ("r3_fs_abs_spread_le3_QB", '(d["f_abs_spread"]<=3) & (d["f_is_qb"]==1)'),
    ("r3_fs_abs_spread_le3_RB", '(d["f_abs_spread"]<=3) & (d["f_is_rb"]==1)'),
    ("r3_fs_abs_spread_le3_route_ge50", '(d["f_abs_spread"]<=3) & (d["f_route"]>=0.50)'),
    ("r3_fs_total_le40_RB", '(d["f_total"]<=40) & (d["f_is_rb"]==1)'),
    ("r3_fs_total_le40_route_ge50", '(d["f_total"]<=40) & (d["f_route"]>=0.50)'),
    ("r3_fs_total_le40_snap_ge80", '(d["f_total"]<=40) & (d["f_snap"]>=0.80)'),
    ("r3_fs_total_le40_QB", '(d["f_total"]<=40) & (d["f_is_qb"]==1)'),
    ("r3_fs_total_ge48_route_ge50", '(d["f_total"]>=48) & (d["f_route"]>=0.50)'),
    ("r3_fs_total_ge48_side_YES", '(d["f_total"]>=48) & (d["side"]=="YES")'),
    # rest bins not tested before
    ("r3_fs_rest_eq6", 'd["f_rest"]==6'),
    ("r3_fs_rest_le6", 'd["f_rest"]<=6'),
    ("r3_fs_rest_eq8", 'd["f_rest"]==8'),
    ("r3_fs_rest_eq6_side_NO", '(d["f_rest"]==6) & (d["side"]=="NO")'),
    ("r3_fs_rest_eq8_side_NO", '(d["f_rest"]==8) & (d["side"]=="NO")'),
    ("r3_fs_rest_eq8_rec_yds", '(d["f_rest"]==8) & (d["market"]=="player_reception_yds")'),
    ("r3_fs_rest_le6_side_NO", '(d["f_rest"]<=6) & (d["side"]=="NO")'),
    ("r3_fs_rest_le6_RB", '(d["f_rest"]<=6) & (d["f_is_rb"]==1)'),
    # modal / ewm new combos
    ("r3_fs_modal_ge10_rest_le5", '(d["f_line_vs_modal"]>=10) & (d["f_rest"]<=5)'),
    ("r3_fs_modal_le_m2_rest_le5", '(d["f_line_vs_modal"]<=-2) & (d["f_rest"]<=5)'),
    ("r3_fs_modal_le_m2_side_NO", '(d["f_line_vs_modal"]<=-2) & (d["side"]=="NO")'),
    ("r3_fs_modal_ge10_rush_yds", '(d["f_line_vs_modal"]>=10) & (d["market"]=="player_rush_yds")'),
    ("r3_fs_ewm5_ge_line_RB", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_is_rb"]==1)'),
    ("r3_fs_ewm5_ge_line_WR", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_is_wr"]==1)'),
    ("r3_fs_ewm5_ge_line_TE", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_is_te"]==1)'),
    ("r3_fs_ewm5_ge_line_rest_le6", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_rest"]<=6)'),
    ("r3_fs_ewm5_ge_line_abs_spread_ge7", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_ewm5_lt_line_side_NO", '(d["f_ewm5_stat"]<d["line"]) & (d["side"]=="NO")'),
    ("r3_fs_ewm5_ge_line_modal_ge0", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_line_vs_modal"]>=0)'),
    ("r3_fs_ewm5_ge_line_modal_le_m2", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_line_vs_modal"]<=-2)'),
    # reconstructed trailing prior-over features (strictly prior dates)
    ("r3_fs_prior_hit_low", 'd["fs_prior_hit"]<0.85'),
    ("r3_fs_prior_hit_low80", 'd["fs_prior_hit"]<0.80'),
    ("r3_fs_prior_hit_high", 'd["fs_prior_hit"]>=0.95'),
    ("r3_fs_prior_low_spread_ge7", '(d["fs_prior_hit"]<0.85) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_prior_low_spread_ge10", '(d["fs_prior_hit"]<0.85) & (d["f_abs_spread"]>=10)'),
    ("r3_fs_prior_low_side_NO", '(d["fs_prior_hit"]<0.85) & (d["side"]=="NO")'),
    ("r3_fs_prior_high_spread_ge7", '(d["fs_prior_hit"]>=0.95) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_prior_low_rest_le6", '(d["fs_prior_hit"]<0.85) & (d["f_rest"]<=6)'),
    ("r3_fs_prior_low_rec_yds", '(d["fs_prior_hit"]<0.85) & (d["market"]=="player_reception_yds")'),
    ("r3_fs_prior_high_side_NO", '(d["fs_prior_hit"]>=0.95) & (d["side"]=="NO")'),
    ("r3_fs_prior_low_spread_ge7_side_NO", '(d["fs_prior_hit"]<0.85) & (d["f_abs_spread"]>=7) & (d["side"]=="NO")'),
    ("r3_fs_prior_low_spread_ge7_recyds", '(d["fs_prior_hit"]<0.85) & (d["f_abs_spread"]>=7) & (d["market"]=="player_reception_yds")'),
    ("r3_fs_line_rel_lo", 'd["fs_line_rel"]<0.90'),
    ("r3_fs_line_rel_hi", 'd["fs_line_rel"]>1.10'),
    # player recent density (fs)
    ("r3_fs_player_tif_rest_le6", 'd["tif_player"] & (d["f_rest"]<=6)'),
    ("r3_fs_player_tif_abs_spread_ge7", 'd["tif_player"] & (d["f_abs_spread"]>=7)'),
    ("r3_fs_player_tif_side_NO", 'd["tif_player"] & (d["side"]=="NO")'),
    ("r3_fs_player_dense14", 'd["player_dense14"]'),
    ("r3_fs_player_dense14_side_NO", 'd["player_dense14"] & (d["side"]=="NO")'),
    ("r3_fs_player_prior_ge3", 'd["fs_prior_games"]>=3'),
    ("r3_fs_player_prior_le1", 'd["fs_prior_games"]<=1'),
    ("r3_neg_day_mod4", '(d["date"].dt.day % 4)==0'),
    ("r3_neg_month_mod4", '(d["date"].dt.month % 4)==0'),
]

D_NEW = [
    ("r3_fs_snap_ge80_spread_ge7", '(d["f_snap"]>=0.80) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_route_ge50_rest_le5", '(d["f_route"]>=0.50) & (d["f_rest"]<=5)'),
    ("r3_fs_route_ge50_abs_spread_ge7", '(d["f_route"]>=0.50) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_route_ge45_wind_ge13", '(d["f_route"]>=0.45) & (d["f_wind"]>=13)'),
    ("r3_fs_wopr_ge60_rest_le5", '(d["f_wopr"]>=0.60) & (d["f_rest"]<=5)'),
    ("r3_fs_usage_ge8_rest_le5", '(d["f_ewm5_usage"]>=8) & (d["f_rest"]<=5)'),
    ("r3_fs_wind_ge13_RB", '(d["f_wind"]>=13) & (d["f_is_rb"]==1)'),
    ("r3_fs_temp_le42_RB", '(d["f_temp"]<=42) & (d["f_is_rb"]==1)'),
    ("r3_fs_implied_le17_RB", '(d["f_implied"]<=17) & (d["f_is_rb"]==1)'),
    ("r3_fs_implied_ge25_route_ge50", '(d["f_implied"]>=25) & (d["f_route"]>=0.50)'),
    ("r3_fs_abs_spread_ge10_RB", '(d["f_abs_spread"]>=10) & (d["f_is_rb"]==1)'),
    ("r3_fs_abs_spread_le3_RB", '(d["f_abs_spread"]<=3) & (d["f_is_rb"]==1)'),
    ("r3_fs_total_le40_RB", '(d["f_total"]<=40) & (d["f_is_rb"]==1)'),
    ("r3_fs_rest_eq6", 'd["f_rest"]==6'),
    ("r3_fs_rest_eq8", 'd["f_rest"]==8'),
    ("r3_fs_rest_le6_RB", '(d["f_rest"]<=6) & (d["f_is_rb"]==1)'),
    ("r3_fs_modal_le_m2_rest_le5", '(d["f_line_vs_modal"]<=-2) & (d["f_rest"]<=5)'),
    ("r3_fs_ewm5_ge_line_RB", '(d["f_ewm5_stat"]>=d["line"]) & (d["f_is_rb"]==1)'),
    ("r3_fs_ewm5_lt_line_side_NO", '(d["f_ewm5_stat"]<d["line"]) & (d["side"]=="NO")'),
    ("r3_fs_prior_hit_low", 'd["fs_prior_hit"]<0.85'),
    ("r3_fs_prior_hit_high", 'd["fs_prior_hit"]>=0.95'),
    ("r3_fs_prior_low_spread_ge7", '(d["fs_prior_hit"]<0.85) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_prior_low_side_NO", '(d["fs_prior_hit"]<0.85) & (d["side"]=="NO")'),
    ("r3_fs_prior_high_spread_ge7", '(d["fs_prior_hit"]>=0.95) & (d["f_abs_spread"]>=7)'),
    ("r3_fs_prior_low_rec_yds", '(d["fs_prior_hit"]<0.85) & (d["market"]=="player_reception_yds")'),
    ("r3_fs_line_rel_lo", 'd["fs_line_rel"]<0.90'),
    ("r3_fs_player_tif_rest_le6", 'd["tif_player"] & (d["f_rest"]<=6)'),
    ("r3_fs_player_dense14", 'd["player_dense14"]'),
    ("r3_fs_player_prior_ge3", 'd["fs_prior_games"]>=3'),
    ("r3_neg_day_mod4", '(d["date"].dt.day % 4)==0'),
]


def add_fs_trailing(fs):
    """Reconstruct strictly-prior player/family hit + line and recent density."""
    fs = fs.copy()
    fs["date"] = pd.to_datetime(fs["date"])
    fam = np.where(fs["market"].str.contains("reception", case=False, na=False),
                   "Receiving",
                   np.where(fs["market"].str.contains("rush", case=False, na=False),
                            "Rushing", "Other"))
    fs["fam2"] = fam
    h = fs[fs["player_key"].notna() & fs["line"].notna()].copy()
    agg = h.groupby(["player_key", "fam2", "date"], as_index=False).agg(
        g_hit=("hit", "mean"), g_line=("line", "mean"), g_n=("hit", "size"))
    agg = agg.sort_values(["player_key", "fam2", "date"])
    grp = agg.groupby(["player_key", "fam2"])
    agg["games_cum"] = grp.cumcount() + 1
    agg["cum_n"] = grp["g_n"].cumsum()
    agg["hit_x_n"] = agg["g_hit"] * agg["g_n"]
    agg["line_x_n"] = agg["g_line"] * agg["g_n"]
    agg["cum_hit"] = grp["hit_x_n"].cumsum()
    agg["cum_line"] = grp["line_x_n"].cumsum()
    hist = agg[["player_key", "fam2", "date", "games_cum", "cum_n",
                "cum_hit", "cum_line"]].copy()
    for c in ["fs_prior_games", "fs_prior_hit", "fs_prior_line"]:
        fs[c] = np.nan
    hgroups = {k: v.sort_values("date") for k, v in hist.groupby(["player_key", "fam2"])}
    for (pk, f2), g in fs.groupby(["player_key", "fam2"], dropna=False):
        hh = hgroups.get((pk, f2))
        if hh is None or len(hh) == 0:
            continue
        dts = hh["date"].to_numpy(dtype="datetime64[ns]")
        pos = np.searchsorted(dts, g["date"].to_numpy(dtype="datetime64[ns]"),
                              side="left") - 1
        valid = pos >= 0
        if not valid.any():
            continue
        idxs = g.index[valid]
        pv = pos[valid]
        fs.loc[idxs, "fs_prior_games"] = hh["games_cum"].to_numpy()[pv]
        pn = hh["cum_n"].to_numpy()[pv]
        fs.loc[idxs, "fs_prior_hit"] = np.where(pn > 0, hh["cum_hit"].to_numpy()[pv] / pn, np.nan)
        fs.loc[idxs, "fs_prior_line"] = np.where(pn > 0, hh["cum_line"].to_numpy()[pv] / pn, np.nan)
    fs["fs_line_rel"] = np.where(
        fs["fs_prior_line"].notna() & (fs["fs_prior_line"] > 0),
        fs["line"] / fs["fs_prior_line"], np.nan)
    # player recent density (strictly prior dates)
    pd_dates = fs[["player_key", "date"]].dropna().drop_duplicates()
    pd_dates = pd_dates.sort_values(["player_key", "date"])
    map_dense = {}
    for pk, grp in pd_dates.groupby("player_key", sort=False):
        ds = grp["date"].to_numpy()
        for i, dt in enumerate(ds):
            prior = ds[:i]
            c14 = int(np.sum((dt - prior) <= np.timedelta64(14, "D")))
            map_dense[(pk, dt)] = c14 >= 2
    fs["player_dense14"] = [
        bool(map_dense.get((pk, dt), False))
        if pd.notna(pk) and pd.notna(dt) else False
        for pk, dt in zip(fs["player_key"], fs["date"])
    ]
    return fs


def mask_hash(mask):
    b = mask.fillna(False).astype(bool).to_numpy()
    return hashlib.sha1(np.packbits(b).tobytes()).hexdigest()


def bootstrap_ci_games(sub, n_boot=500, seed=42):
    if len(sub) == 0:
        return (None, None)
    rng = np.random.default_rng(seed)
    y = (sub["hit"].to_numpy(dtype=float) - sub["price"].to_numpy(dtype=float))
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


def audit_candidate(d, expr, label):
    mask = eval(expr, {"np": np, "pd": pd, "d": d}).fillna(False).astype(bool)
    s = d[mask]
    if len(s) == 0:
        return dict(label=label, n=0)
    base = float(s["hit"].mean() - s["price"].mean())
    gg = s.groupby("game").apply(lambda x: pd.Series({
        "n": len(x), "hit": x["hit"].mean(), "price": x["price"].mean(),
        "edge": x["hit"].mean() - x["price"].mean()}))
    loo, lodo = [], []
    for gid in s["game"].unique():
        s2 = s[s["game"] != gid]
        if len(s2) >= 5:
            loo.append(float(s2["hit"].mean() - s2["price"].mean()))
    for dt in s["date"].unique():
        s2 = s[s["date"] != dt]
        if len(s2) >= 5:
            lodo.append(float(s2["hit"].mean() - s2["price"].mean()))
    ci = bootstrap_ci_games(s)
    out = dict(
        label=label, n=int(len(s)),
        hit=round(float(s["hit"].mean()), 4),
        price=round(float(s["price"].mean()), 4),
        edge=round(base, 4),
        games=int(s["game"].nunique()), dates=int(s["date"].nunique()),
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
        side={str(k): dict(
            n=int(len(v)), edge=round(float(v["hit"].mean() - v["price"].mean()), 4))
            for k, v in s.groupby("side")},
        per_game={str(k): dict(
            n=int(v["n"]), hit=round(float(v["hit"]), 3),
            price=round(float(v["price"]), 3),
            edge=round(float(v["edge"]), 3))
            for k, v in gg.iterrows()},
    )
    return out


def main():
    t0 = time.time()
    df = r2.load_2026()
    df = add_venue_form_features(df)
    df = add_player_density_2026(df)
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

    A_NEW = dedup(CORE_NEW + A_EXTRA)
    B_NEW = dedup(CORE_NEW + B_EXTRA)
    C_NEW_L = dedup(C_NEW)
    D_NEW_L = dedup(D_NEW)

    def disc_eval(d, expr):
        return eval(expr, {"np": np, "pd": pd, "d": d}).fillna(False).astype(bool)

    # mask-hash dedup against R1/R2 definitions on each universe
    prior_masks = {"A": set(), "B": set()}
    for nm, ex in r1.A_NEW:
        prior_masks["A"].add(mask_hash(disc_eval(A, ex)))
    for nm, ex in r1.B_NEW:
        prior_masks["B"].add(mask_hash(disc_eval(B, ex)))
    for nm, ex in r2.A_NEW:
        prior_masks["A"].add(mask_hash(disc_eval(A, ex)))
    for nm, ex in r2.B_NEW:
        prior_masks["B"].add(mask_hash(disc_eval(B, ex)))
    skipped_prior = {"A": 0, "B": 0}
    A_use, B_use = [], []
    for nm, ex in A_NEW:
        if mask_hash(disc_eval(A, ex)) in prior_masks["A"]:
            skipped_prior["A"] += 1
            continue
        A_use.append((nm, ex))
    for nm, ex in B_NEW:
        if mask_hash(disc_eval(B, ex)) in prior_masks["B"]:
            skipped_prior["B"] += 1
            continue
        B_use.append((nm, ex))
    A_NEW, B_NEW = A_use, B_use
    print("skipped identical-to-prior masks", skipped_prior, flush=True)

    def run_ab(d, variants, family, universe):
        rows = []
        seen_hashes = {}
        for name, expr in variants:
            mask = disc_eval(d, expr)
            row = conservative_p(d, mask, name, family, universe)
            h = mask_hash(mask)
            row["mask_duplicate_in_r3"] = (h in seen_hashes)
            seen_hashes.setdefault(h, name)
            if row["n"] > 0 and not row["mask_duplicate_in_r3"]:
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

    def sig_row(df):
        return (df["n"].astype(int).astype(str) + "|" +
                df["hit"].fillna(-1).round(6).astype(str) + "|" +
                df["price"].fillna(-1).round(6).astype(str) + "|" +
                df["games"].fillna(-1).astype(int).astype(str))

    prior_sig = {}
    for pth in [os.path.join(PRIOR0, "variant_ledger_real2026.csv"),
                os.path.join(PRIOR1, "variant_ledger_ab.csv"),
                os.path.join(PRIOR2, "variant_ledger_ab.csv")]:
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
                        (~lab["mask_duplicate_in_r3"]))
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

    fs = add_fs_trailing(r2.build_fs())
    fs_hi = fs[(fs["ask"] >= 0.80) & (fs["ask"] < 0.95)].copy()
    fs_hi["price"] = fs_hi["ask"]
    lc = pd.DataFrame([r2.fs_eval(fs_hi, disc_eval(fs_hi, e), n, "C_fs_hi",
                                  "fs_parlay_legs_0.80_0.95")
                       for n, e in C_NEW_L])
    lc["bh_q_family"] = disc.bh_qvalues(lc["p_cons"].tolist())
    lc.to_csv(os.path.join(HERE, "variant_ledger_c.csv"), index=False)
    ld = pd.DataFrame([r2.fs_eval(fs, disc_eval(fs, e), n, "D_fs_all",
                                  "fs_parlay_legs_all")
                       for n, e in D_NEW_L])
    ld["bh_q_family"] = disc.bh_qvalues(ld["p_cons"].tolist())
    ld.to_csv(os.path.join(HERE, "variant_ledger_d.csv"), index=False)
    # flag C/D rows identical to prior C/D result signatures
    prior_c_sig = {}
    for pth in [os.path.join(PRIOR0, "variant_ledger_fs_hi.csv"),
                os.path.join(PRIOR1, "variant_ledger_c.csv"),
                os.path.join(PRIOR2, "variant_ledger_c.csv")]:
        if os.path.exists(pth):
            pp = pd.read_csv(pth)
            pp = pp[pp["n"] > 0].copy()
            if len(pp):
                pp["sig"] = (pp["n"].astype(int).astype(str) + "|" +
                             pp["hit"].fillna(-1).round(6).astype(str) + "|" +
                             pp["price"].fillna(-1).round(6).astype(str) + "|" +
                             pp["games"].fillna(-1).astype(int).astype(str))
                for s_, nm_ in zip(pp["sig"], pp["variant"].astype(str)):
                    prior_c_sig.setdefault(s_, nm_)
    lc["sig"] = sig_row(lc)
    lc["duplicate_of_prior"] = (lc["n"] > 0) & lc["sig"].isin(prior_c_sig)
    lc["dup_prior_match"] = lc["sig"].map(prior_c_sig).fillna("")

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
                             negative_control=r["variant"].startswith("r3_neg_")))
    capped = []
    for fam in ["A_real_band", "B_kalshi85_95"]:
        fc = [c for c in cand if c["family"] == fam]
        bh = [c for c in fc if c["bh_q_family"] <= QUANT or c["bh_q_combined"] <= QUANT]
        rest = [c for c in fc if c not in bh]
        capped += bh + rest[:max(0, 12 - len(bh))]
    frozen = dict(family_M_new_confirmatory=M, bh_q=QUANT,
                  bonferroni_alpha=ALPHA_BONF / M if M else None,
                  candidates=capped)
    with open(os.path.join(HERE, "refill3_frozen_rules.json"), "w") as f:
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
    with open(os.path.join(HERE, "refill3_holdout_eval.json"), "w") as f:
        json.dump(ho, f, indent=1, default=str)

    # ---------------- red-team audits of R2 candidates ----------------
    r2_map = dict(r2.A_NEW + r2.B_NEW)
    r2ho = json.load(open(os.path.join(PRIOR2, "refill2_holdout_eval.json")))
    r2frozen = json.load(open(os.path.join(PRIOR2, "refill2_frozen_rules.json")))
    r2ab = pd.read_csv(os.path.join(PRIOR2, "variant_ledger_ab.csv"))
    rt = dict(
        r2_variants_nonempty=int((r2ab["n"] > 0).sum()),
        r2_variants_defined=int(len(r2ab)),
        r2_bh_family_pass=int((r2ab["bh_q_family"] <= 0.10).sum()),
        r2_bh_combined_pass=int((r2ab["bh_q_combined"] <= 0.10).sum()),
        r2_bonf_pass=int(r2ab["bonf_pass"].fillna(False).sum()),
        r2_frozen_n=len(r2frozen["candidates"]),
        r2_holdout_verdicts=r2ho["verdict_counts"],
        r2_holdout_n_dist=(pd.Series([c["holdout_n"] for c in r2ho["candidates"]])
                           .value_counts().sort_index().to_dict()),
        r2_holdout_games=r2ho["holdout_games"],
        r2_holdout_rows=r2ho["holdout_rows"],
    )
    # main R2 candidate audit on discovery A and B only (holdout already scored by R2)
    r2_rt = {}
    for nm in ["r2_prior_hit_low_spread_ge7"]:
        expr = r2_map[nm]
        r2_rt[nm] = {
            "A_real_band": audit_candidate(A, expr, "A"),
            "B_kalshi85_95": audit_candidate(B, expr, "B"),
            "rule_expr": expr,
        }
        for tag, d in [("A", A), ("B", B)]:
            parents = {}
            for label, m in [
                ("prior_low", d["prior_hit"] < 0.85),
                ("spread_ge7", d["spread_ge7"]),
                ("prior_low_and_ge7", disc_eval(d, expr)),
                ("prior_low_and_ge7_prop", disc_eval(d, expr) & d["is_prop"]),
                ("prior_low_and_ge7_side_no", disc_eval(d, expr) & (d["side"] == "no")),
            ]:
                s = d[m.fillna(False)]
                parents[label] = dict(
                    n=int(len(s)),
                    hit=round(float(s["hit"].mean()), 4) if len(s) else None,
                    price=round(float(s["price"].mean()), 4) if len(s) else None,
                    edge=round(float(s["hit"].mean() - s["price"].mean()), 4) if len(s) else None,
                    games=int(s["game"].nunique()) if len(s) else 0)
            r2_rt[nm][tag + "_parents"] = parents
    # R2 top fold-stable A cells red-team (concentration / cross-universe)
    r2_top = []
    f = r2ab[(r2ab["family"] == "A_real_band") & (r2ab["n"] >= 15) &
             (r2ab["fold_stable"] == True)].copy()  # noqa: E712
    f["abs_edge"] = f["edge"].abs()
    for _, r in f.sort_values("abs_edge", ascending=False).head(8).iterrows():
        nm = r["variant"]
        if nm not in r2_map:
            continue
        a_aud = audit_candidate(A, r2_map[nm], "A")
        b_aud = audit_candidate(B, r2_map[nm], "B")
        r2_top.append(dict(
            variant=nm,
            discovery_n=int(r["n"]),
            discovery_hit=round(float(r["hit"]), 4),
            discovery_price=round(float(r["price"]), 4),
            discovery_edge=round(float(r["edge"]), 4),
            discovery_games=int(r["games"]),
            A={"n": a_aud.get("n"), "edge": a_aud.get("edge"),
               "top_date_share": a_aud.get("top_date_share"),
               "top_game_share": a_aud.get("top_game_share"),
               "loo_range": a_aud.get("loo_game_edge"),
               "lodo_range": a_aud.get("lodo_date_edge"),
               "same_sign_lodo": a_aud.get("same_sign_all_lodo"),
               "boot_ci95": a_aud.get("boot_ci95_game")},
            B={"n": b_aud.get("n"), "edge": b_aud.get("edge"),
               "hit": b_aud.get("hit"), "price": b_aud.get("price")},
        ))
    r2_rt["r2_top_A_audit"] = r2_top
    # fs analog of the R2 candidate (new variants already in C/D ledgers)
    fs_analog = {}
    for nm in ["r3_fs_prior_low_spread_ge7", "r3_fs_prior_low_spread_ge10",
               "r3_fs_prior_hit_low", "r3_fs_prior_hit_high"]:
        for led, tag in [(lc, "C_fs_hi"), (ld, "D_fs_all")]:
            row = led[led["variant"] == nm]
            if len(row):
                r = row.iloc[0]
                fs_analog[f"{tag}::{nm}"] = dict(
                    n=int(r["n"]), hit=round(float(r["hit"]), 4),
                    price=round(float(r["price"]), 4),
                    edge_vs_comp=round(float(r["edge_vs_comp"]), 4),
                    games=int(r["games"]), dates=int(r["dates"]),
                    p_cons=round(float(r["p_cons"]), 4),
                    bh_q_family=round(float(r["bh_q_family"]), 4),
                    fold_stable=bool(r["fold_stable"]),
                    fold_detail=r["fold_detail"])
    r2_rt["fs_analog"] = fs_analog
    with open(os.path.join(HERE, "redteam_r2_audit.json"), "w") as f:
        json.dump(r2_rt, f, indent=1, default=str)
    with open(os.path.join(HERE, "redteam_ledgers_audit.json"), "w") as f:
        json.dump(rt, f, indent=1, default=str)

    # ---------------- summary ----------------
    def brief(f, col="edge", k=15):
        f = f[f["valid_new"]].copy()
        f["abs_edge"] = f[col].abs()
        out = []
        for _, r in f.sort_values("abs_edge", ascending=False).head(k).iterrows():
            out.append(dict(
                variant=r["variant"], n=int(r["n"]),
                hit=round(float(r["hit"]), 4),
                price=round(float(r["price"]), 4),
                edge=round(float(r[col]), 4),
                games=int(r["games"]), dates=int(r["dates"]),
                p_cons=round(float(r["p_cons"]), 4) if pd.notna(r["p_cons"]) else None,
                bh_q_family=round(float(r["bh_q_family"]), 4) if pd.notna(r["bh_q_family"]) else None,
                bh_q_combined=round(float(r["bh_q_combined"]), 4) if pd.notna(r["bh_q_combined"]) else None,
                fold_stable=bool(r["fold_stable"]),
                fold_detail=r["fold_detail"]))
        return out

    def top_fs(led, k=15):
        f = led[led["n"] >= 15].copy()
        if f.empty:
            return []
        f["abs_edge"] = f["edge_vs_comp"].abs()
        out = []
        for _, r in f.sort_values("abs_edge", ascending=False).head(k).iterrows():
            out.append(dict(
                variant=r["variant"], n=int(r["n"]),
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
        script="gb200_031_r3_refill3.py",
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
            C_defined=len(C_NEW_L), C_nonempty=int((lc["n"] > 0).sum()),
            C_unique_new=int(((lc["n"] > 0) & (~lc["duplicate_of_prior"])).sum()),
            D_defined=len(D_NEW_L), D_nonempty=int((ld["n"] > 0).sum()),
            total_defined=len(A_NEW) + len(B_NEW) + len(C_NEW_L) + len(D_NEW_L),
            total_nonempty=int((la["n"] > 0).sum() + (lb["n"] > 0).sum() +
                               (lc["n"] > 0).sum() + (ld["n"] > 0).sum()),
            total_unique_new=int(la["valid_new"].sum() + lb["valid_new"].sum() +
                                 ((lc["n"] > 0) & (~lc["duplicate_of_prior"])).sum() +
                                 (ld["n"] > 0).sum()),
            skipped_identical_to_prior=skipped_prior,
            r3_duplicate_masks=int(lab["mask_duplicate_in_r3"].sum()),
            duplicate_of_prior_nonempty=int(lab["duplicate_of_prior"].sum()),
            duplicate_of_prior_variants=dup_prior_list,
            C_duplicate_of_prior_nonempty=int(lc["duplicate_of_prior"].sum()),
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
        top_A=brief(la, "edge", 18),
        top_B=brief(lb, "edge", 18),
        top_C=top_fs(lc, 18),
        top_D=top_fs(ld, 12),
        frozen_n=len(capped),
        holdout_verdict_counts=vc,
        redteam_r2_ledgers=rt,
        redteam_r2_candidate=r2_rt,
    )
    with open(os.path.join(HERE, "refill3_summary.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)

    # append one summary line to study multiple-testing ledger
    rec = {
        "recorded_pt": time.strftime("%Y-%m-%d %H:%M"),
        "lane": "freebuff", "key": "GB200-031-R3_refill3",
        "theme": "G_minutes_rest", "sport": "NFL", "refill_pass": 3,
        "variants_logged": summary["new_variant_counts"]["total_defined"],
        "variants_evaluated": summary["new_variant_counts"]["total_nonempty"],
        "variant_breakdown": summary["new_variant_counts"],
        "bh_pass_q10": summary["bh_pass"],
        "bonf_pass": summary["bh_pass"]["bonf"],
        "holdout_verdicts": vc,
        "redteam_r2": rt,
    }
    led_path = os.path.join(ROOT, "research", "gb200_zero_miss",
                            "multiple_testing_ledger_gb200.jsonl")
    lines = []
    if os.path.exists(led_path):
        with open(led_path, "r") as f:
            for ln in f:
                if "GB200-031-R3_refill3" in ln:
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
    print("R2 ledgers audit:", rt)
    print("TOP A:")
    print(pd.DataFrame(summary["top_A"])[
        ["variant", "n", "hit", "price", "edge", "games", "bh_q_family",
         "fold_stable"]].head(12).to_string(index=False))
    print("TOP B:")
    print(pd.DataFrame(summary["top_B"])[
        ["variant", "n", "hit", "price", "edge", "games", "bh_q_family",
         "fold_stable"]].head(12).to_string(index=False))
    print("TOP C:")
    print(pd.DataFrame(summary["top_C"])[
        ["variant", "n", "hit", "price", "edge_vs_comp", "games", "p_cons",
         "bh_q_family", "fold_stable"]].head(12).to_string(index=False))
    print("HOLDOUT cands:")
    if hrows:
        print(pd.DataFrame(hrows)[
            ["family", "variant", "discovery_n", "discovery_hit", "discovery_price",
             "fold_stable", "holdout_n", "holdout_hit", "holdout_price", "verdict"]]
              .to_string(index=False))
    print(f"done {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
