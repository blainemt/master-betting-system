#!/usr/bin/env python3
"""GB200-001 refill pass 3 -- shared loaders, new features, cluster stats.

Research only. Reads derived research extracts read-only. Never touches .db files.
Holdout = is_holdout == 1 (placed_date >= 2026-12-28). Discovery scripts only use
is_holdout == 0 rows for any selection/statistic.
"""
import math
import numpy as np
import pandas as pd
from scipy import stats as _st
from base_defs import (BASE, HOLDOUT_START, add_folds, bh_mask, cluster_stats,
                       cluster_stats_both, fold_info, logo_worst, lodo_worst,
                       load_kalshi_nba, KEY_DIMS, NEW_DIMS, FEATURE_COLS)


def _m(x):
    return np.asarray(x.fillna(False) if hasattr(x, "fillna") else x, dtype=bool)


def load_band_rows(include_holdout=True):
    """NBA 80-95% band rows with all R2 features + new R3 features."""
    d = pd.read_parquet(f"{BASE}/inputs/real_distinct_legs.parquet")
    d = d[(d.sport == "nba") & (d.price >= 0.80) & (d.price < 0.95)].copy()
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)

    pl = pd.to_datetime(d["placed"], format="ISO8601", utc=True)
    pl_et = pl.dt.tz_convert("America/New_York")
    d["placed_et_hour"] = pl_et.dt.hour
    d["placed_et_dow"] = pl_et.dt.dayofweek
    st = pd.to_datetime(d["start"], format="ISO8601", utc=True)
    st_et_date = st.dt.tz_convert("America/New_York").dt.date
    pl_et_date = pl_et.dt.date
    d["placed_minus_game_days"] = (pd.to_datetime(pl_et_date) - pd.to_datetime(st_et_date)).dt.days

    # extract-context ordering counts (placement-time ordering within game/slate)
    d["_pl"] = pl
    d = d.sort_values(["game_key", "_pl", "ticket"]).reset_index(drop=True)
    d["n_game_band_legs"] = d.groupby("game_key")["ticket"].transform("size")
    d["n_prior_game_legs"] = d.groupby("game_key").cumcount() + 1
    d["n_player_game_legs"] = d.groupby(["game_key", "player"])["ticket"].transform("size")
    d["n_prior_player_legs"] = d.groupby(["game_key", "player"]).cumcount() + 1
    d["slate_games"] = d.groupby("placed_date")["game_key"].transform("nunique")
    d["slate_band_legs"] = d.groupby("placed_date")["ticket"].transform("size")
    d["ngame_mkt"] = d.groupby("game_key")["mtype2"].transform("nunique")
    d = d.drop(columns=["_pl"])

    # ---- R2 base features (same definitions as pass 2) ----
    d["f_market"] = d["mtype2"].fillna(d["mtype"]).astype(str)
    d["f_side"] = d["side"].astype(str)
    d["f_band"] = pd.cut(d["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95],
                         labels=["80-83", "83-86", "86-89", "89-92", "92-95"]).astype(str)
    d["f_price1c"] = d["price"].round(2).map(lambda v: f"{v:.2f}")
    d["f_live"] = d["live"].map({True: "live", False: "pregame"}).fillna("unk")
    d["f_prot"] = d["prot"].map({True: "prot", False: "unprot"}).fillna("unk")
    lead = pd.cut(d["lead_h"], [-1e9, 0.0, 1, 3, 8, 24, 1e9],
                  labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str)
    lead = lead.where(~d["live"].fillna(False).astype(bool), "after_start")
    d["f_lead_h"] = lead.fillna("unk")
    d["f_rest"] = d["rest_days"].map(
        lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))
    d["f_b2b"] = d["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
    d["f_spread"] = pd.cut(d["abs_spread"], [-0.01, 3, 6, 9, 13, 100],
                           labels=["0-3", "3-6", "6-9", "9-13", "13+"]).astype(str)
    d["f_l5min"] = pd.cut(d["base_l5_min"], [0, 20, 25, 30, 34, 100],
                          labels=["<20", "20-25", "25-30", "30-34", "34+"]).astype(str)
    d.loc[d["base_l5_min"].isna(), "f_l5min"] = "unk"
    d["f_start_rate"] = d["base_start_rate_l10"].map(
        lambda v: "unk" if pd.isna(v) else ("never" if v <= 0.001 else (
            "sometimes" if v < 0.5 else ("mostly" if v < 0.999 else "always"))))
    d["f_dnp5"] = d["base_dnp_l5"].map(
        lambda v: "unk" if pd.isna(v) else ("0" if v == 0 else "1+"))
    d["f_gap"] = pd.cut(d["gap"], [-1e9, -0.05, -0.02, 0.0, 0.02, 0.05, 1e9],
                        labels=["<-5c", "-5..-2c", "-2..0c", "0..2c", "2..5c", "5c+"]).astype(str)
    d.loc[d["mp"].isna(), "f_gap"] = "no_model"
    d["f_model"] = pd.cut(d["mp"], [0, 0.80, 0.85, 0.90, 0.95, 1.01], right=False,
                          labels=["<80", "80-85", "85-90", "90-95", "95+"]).astype(str)
    d.loc[d["mp"].isna(), "f_model"] = "no_model"
    d["f_home_away"] = d["home_away"].fillna("unk").astype(str)
    d["f_opp_b2b"] = d["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
    d["f_period"] = d["period"].fillna("unk").astype(str)

    # ---- R2 refill-2 dimensions ----
    d["f_ntix"] = pd.cut(d["n_tickets"], [0, 1, 2, 3, 5, 100],
                         labels=["1", "2", "3", "4-5", "6+"]).astype(str)
    d["f_ngame"] = pd.cut(d["n_game_band_legs"], [0, 5, 12, 25, 1000],
                          labels=["1-5", "6-12", "13-25", "26+"]).astype(str)
    d["f_nprior"] = pd.cut(d["n_prior_game_legs"], [0, 3, 8, 16, 1000],
                           labels=["1-3", "4-8", "9-16", "17+"]).astype(str)
    d["f_pglevels"] = pd.cut(d["n_player_game_legs"], [0, 1, 2, 100],
                             labels=["1", "2", "3+"]).astype(str)
    d["f_pprior"] = pd.cut(d["n_prior_player_legs"], [0, 1, 2, 100],
                           labels=["1", "2", "3+"]).astype(str)
    rdelta = d["base_l5_min"] - d["base_season_min"]
    d["f_roledelta"] = pd.cut(rdelta, [-1e9, -2, 0, 2, 4, 1e9],
                              labels=["<-2", "-2..0", "0..2", "2..4", "4+"]).astype(str)
    d.loc[rdelta.isna(), "f_roledelta"] = "unk"
    d["f_l10min"] = pd.cut(d["base_l10_min"], [0, 20, 25, 30, 34, 100],
                           labels=["<20", "20-25", "25-30", "30-34", "34+"]).astype(str)
    d.loc[d["base_l10_min"].isna(), "f_l10min"] = "unk"
    d["f_seasonmin"] = pd.cut(d["base_season_min"], [0, 20, 25, 30, 34, 100],
                              labels=["<20", "20-25", "25-30", "30-34", "34+"]).astype(str)
    d.loc[d["base_season_min"].isna(), "f_seasonmin"] = "unk"
    d["f_hour"] = pd.cut(d["placed_et_hour"], [-1, 5, 11, 14, 17, 20, 23],
                         labels=["0-5", "6-11", "12-14", "15-17", "18-20", "21-23"]).astype(str)
    d["f_weekend"] = np.where(d["placed_et_dow"] >= 5, "weekend", "weekday")
    lh = pd.cut(d["lead_h"], [-1e9, 0.0, 0.25, 0.5, 1, 2, 4, 8, 24, 1e9],
                labels=["after_start", "0-0.25h", "0.25-0.5h", "0.5-1h", "1-2h",
                        "2-4h", "4-8h", "8-24h", "24h+"]).astype(str)
    lh = lh.where(~d["live"].fillna(False).astype(bool), "after_start")
    d["f_leadfine"] = lh.fillna("unk")

    def _startfine(v):
        if pd.isna(v):
            return "unk"
        if v <= 0.001:
            return "0"
        if v <= 0.3:
            return "(0,0.3]"
        if v <= 0.6:
            return "(0.3,0.6]"
        if v <= 0.9:
            return "(0.6,0.9]"
        if v < 0.999:
            return "(0.9,1)"
        return "1"
    d["f_startfine"] = d["base_start_rate_l10"].map(_startfine)
    series_counts = d["series"].value_counts()
    keep_series = set(series_counts[series_counts >= 30].index)
    d["f_series"] = np.where(d["series"].isin(keep_series), d["series"].astype(str), "other")
    d["f_mpdef"] = np.select(
        [(d["cal_p"].notna() & d["model_p"].notna()),
         (d["cal_p"].notna() & d["model_p"].isna()),
         (d["cal_p"].isna() & d["model_p"].notna())],
        ["both", "cal_only", "model_only"], "none")
    cmd = d["cal_p"] - d["model_p"]
    d["f_calmod"] = pd.cut(cmd, [-1e9, -0.02, 0.0, 0.02, 1e9],
                           labels=["<-2c", "-2..0c", "0..2c", "2c+"]).astype(str)
    d.loc[cmd.isna(), "f_calmod"] = "na"
    d["f_spreadfine"] = pd.cut(d["abs_spread"], [-0.01, 2.5, 5, 8, 11, 15, 100],
                               labels=["0-2.5", "2.5-5", "5-8", "8-11", "11-15", "15+"]).astype(str)
    d.loc[d["abs_spread"].isna(), "f_spreadfine"] = "unk"
    d["f_injury"] = np.where(d["injury_status"].notna(), "listed", "not_listed")
    pg = d["proj_min_logged"] - d["base_l5_min"]
    d["f_projgap"] = pd.cut(pg, [-1e9, -2, 0, 2, 1e9],
                            labels=["<-2", "-2..0", "0..2", "2+"]).astype(str)
    d.loc[pg.isna(), "f_projgap"] = "unk"

    # ---- NEW R3 dimensions ----
    mt = d["mtype2"].fillna(d["mtype"]).astype(str)

    def _mktgrp(m):
        if m in ("prop_pts", "prop_ast"):
            return "pts_ast"
        if m in ("prop_3pt", "prop_reb"):
            return "3pt_reb"
        if m.startswith("prop_"):
            return "prop_other"
        if m in ("total", "team_total"):
            return "totals"
        if m in ("spread", "alt_spread"):
            return "spread_alt"
        if m == "moneyline":
            return "moneyline"
        return "other"
    d["f_mktgrp"] = mt.map(_mktgrp)

    lmid = pd.cut(d["lead_h"], [-1e9, 0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 8.0, 24.0, 1e9],
                  labels=["after_start", "0-0.25h", "0.25-0.5h", "0.5-1h", "1-1.5h",
                          "1.5-2h", "2-3h", "3-4h", "4-8h", "8-24h", "24h+"]).astype(str)
    lmid = lmid.where(~d["live"].fillna(False).astype(bool), "after_start")
    d["f_leadmid"] = lmid.fillna("unk")

    cents = (d["price"] * 100).round().astype(int)
    d["f_price_round5"] = np.where(cents % 5 == 0, "round5", "off5")

    gcent = (d["gap"] * 100).round()
    d["f_gap_rel"] = pd.cut(d["gap"] / d["price"], [-1e9, -0.05, -0.02, 0.0, 0.02, 0.05, 1e9],
                            labels=["<-5%", "-5..-2%", "-2..0%", "0..2%", "2..5%", "5%+"]).astype(str)
    d.loc[d["mp"].isna(), "f_gap_rel"] = "no_model"
    ac = gcent.abs()
    d["f_gap_abs"] = pd.cut(ac, [-0.5, 1.5, 2.5, 5.5, 1e9],
                            labels=["0-1c", "2c", "3-5c", "6c+"]).astype(str)
    d.loc[d["mp"].isna(), "f_gap_abs"] = "no_model"

    d["f_restfine"] = d["rest_days"].map(
        lambda v: "unk" if pd.isna(v) else ("1d_b2b" if v <= 1 else (
            "2d" if v == 2 else ("3d" if v == 3 else "4d+"))))

    d["f_slate_legs"] = pd.cut(d["slate_band_legs"], [0, 30, 60, 100, 10000],
                               labels=["1-30", "31-60", "61-100", "100+"]).astype(str)
    d["f_ngame_mkt"] = pd.cut(d["ngame_mkt"], [0, 1, 2, 4, 100],
                              labels=["1", "2", "3-4", "5+"]).astype(str)
    d["f_dnp2"] = d["base_dnp_l5"].map(
        lambda v: "unk" if pd.isna(v) else ("0" if v == 0 else ("1" if v == 1 else "2+")))
    d["f_placedelay"] = d["placed_minus_game_days"].map(
        lambda v: "unk" if pd.isna(v) else ("game_day" if v >= 0 else (
            "day_before" if v == -1 else "2d+_before")))

    for c in FEATURE_COLS:
        d[c] = d[c].fillna("unk").astype(str)
    for c in ["f_mktgrp", "f_leadmid", "f_price_round5", "f_gap_rel", "f_gap_abs",
              "f_restfine", "f_slate_legs", "f_ngame_mkt", "f_dnp2", "f_placedelay"]:
        d[c] = d[c].fillna("unk").astype(str)

    if not include_holdout:
        d = d[d["is_holdout"] == 0].copy()
    return d


# New R3 dims
R3_DIMS = ["f_mktgrp", "f_leadmid", "f_price_round5", "f_gap_rel", "f_gap_abs",
           "f_restfine", "f_slate_legs", "f_ngame_mkt", "f_dnp2", "f_placedelay"]
UNUSABLE = {"unk", "na", "no_model", "nan", "none"}
# New leadmid levels not previously scanned one-way
LEADMID_NEW_LEVELS = {"1-1.5h", "1.5-2h", "2-3h", "3-4h"}
# f_mktgrp groups with >=2 mtypes (new unions); exclude single-market moneyline
MKTGRP_NEW_LEVELS = {"pts_ast", "3pt_reb", "prop_other", "totals", "spread_alt"}


# ---------- Kalshi extra R3 features ----------
def load_kalshi_nba_r3():
    df = load_kalshi_nba()
    ask = df["ask"].astype(float)
    bid = df["bid"].astype(float)
    cents = (ask * 100).round().astype(int)
    df["f_ask_round5"] = np.where(cents % 5 == 0, "round5", "off5")
    df["f_bidband"] = pd.cut(bid, [-0.001, 0.84, 0.87, 0.90, 0.92, 0.9501],
                             labels=["<85", "85-87", "87-90", "90-92", "92-95"]).astype(str)
    df["f_ask_bin"] = pd.cut(ask, [0.8499, 0.88, 0.91, 0.93, 0.9501],
                             labels=["85-88", "88-91", "91-93", "93-95"]).astype(str)
    return df


# ---------- rule spec helpers ----------
def spec_mask(df, spec):
    """Apply a frozen rule spec to a data frame."""
    if spec["type"] == "cell":
        m = np.ones(len(df), dtype=bool)
        for dim, level in spec["clauses"]:
            m &= (df[dim].astype(str).values == str(level))
        return m
    if spec["type"] == "pred":
        return _pred_mask(df, spec["key"])
    raise ValueError(spec["type"])


def prior_mask(df, key):
    if key == "keep_band92_95_model80_85":
        return ((df.price >= 0.92) & (df.mp >= 0.80) & (df.mp < 0.85)).values
    if key == "keep_band89_92_gap2_5c":
        return ((df.price >= 0.89) & (df.price < 0.92) & (df.gap >= 0.02) & (df.gap < 0.05)).values
    if key == "avoid_prot":
        return df.prot.fillna(False).astype(bool).values
    if key == "avoid_start_rate_sometimes":
        return ((df.base_start_rate_l10 > 0.001) & (df.base_start_rate_l10 < 0.5)).values
    if key == "avoid_live_after_start":
        return df.live.fillna(False).astype(bool).values
    if key == "avoid_model_lt80":
        return (df.mp < 0.80).values
    if key == "avoid_prop_pts_ast":
        return df.mtype.isin(["prop_pts", "prop_ast"]).values
    if key == "avoid_band80_85":
        return (df.price < 0.85).values
    if key == "avoid_model90_95":
        return ((df.mp >= 0.90) & (df.mp < 0.95)).values
    if key == "avoid_spread":
        return (df.mtype == "spread").values
    if key == "keep_totals":
        return df.mtype.isin(["total", "team_total"]).values
    if key == "keep_prop_3pt":
        return (df.mtype == "prop_3pt").values
    if key == "keep_prop_reb":
        return (df.mtype == "prop_reb").values
    if key == "keep_side_no":
        return (df.side == "no").values
    raise KeyError(key)


def _pred_mask(df, key):
    p = df["price"]
    mt = df["mtype"].astype(str)
    mt2 = df["mtype2"].fillna(df["mtype"]).astype(str) if "mtype2" in df.columns else mt
    mp = df["mp"]
    gap = df["gap"]
    sr = df["base_start_rate_l10"]
    l5 = df["base_l5_min"]
    hides = df["base_l10_min"]
    seas = df["base_season_min"]
    sp = df["abs_spread"]
    prot = df["prot"].fillna(False).astype(bool)
    live = df["live"].fillna(False).astype(bool)
    preg = ~live
    side_no = df["side"].astype(str).str.lower() == "no"
    pts_ast = mt.isin(["prop_pts", "prop_ast"])
    three_reb = mt.isin(["prop_3pt", "prop_reb"])
    props = mt.str.startswith("prop_")
    totals = mt.isin(["total", "team_total"])
    band = p
    L = df["lead_h"]
    # prior GB200-001 avoid flags
    f_prot = prot.values
    f_sr = ((sr > 0.001) & (sr < 0.5)).values
    f_live = live.values
    f_mp80 = (mp < 0.80).values
    f_ptast = pts_ast.values
    f_band85 = (p < 0.85).values
    f_mp9095 = ((mp >= 0.90) & (mp < 0.95)).values
    f_spread = (mt == "spread").values

    if key == "B-baseline":
        return np.ones(len(df), dtype=bool)
    if key == "B-nov":
        return (df.placed_date < "2026-12-01").values
    if key == "B-dec":
        return (df.placed_date >= "2026-12-01").values
    # reduced / alternative composites
    if key == "C-prot-or-ptast":
        return ~(f_prot | f_ptast)
    if key == "C-prot-ptast-spread":
        return ~(f_prot | f_ptast | f_spread)
    if key == "C-prot-ptast-live":
        return ~(f_prot | f_ptast | f_live)
    if key == "C-prot-ptast-mp80":
        return ~(f_prot | f_ptast | f_mp80)
    if key == "C-prot-ptast-spread-live":
        return ~(f_prot | f_ptast | f_spread | f_live)
    if key == "C-ptast-spread":
        return ~(f_ptast | f_spread)
    if key == "C-prot-ptast-spread-live-band85":
        return ~(f_prot | f_ptast | f_spread | f_live | f_band85)
    if key == "C-all-avoids":
        return ~(f_prot | f_sr | f_live | f_mp80 | f_ptast | f_band85 | f_mp9095 | f_spread)
    if key == "C-all-avoids-no-prot":
        return ~(f_sr | f_live | f_mp80 | f_ptast | f_band85 | f_mp9095 | f_spread)
    if key == "C-prot-ptast-spread-live-band85-mp80":
        return ~(f_prot | f_ptast | f_spread | f_live | f_band85 | f_mp80)
    if key == "C-prot-ptast-spread-live-band85-mp80-sr":
        return ~(f_prot | f_ptast | f_spread | f_live | f_band85 | f_mp80 | f_sr)

    # pre-specified new 3-way cells
    if key == "T3-lead1to2-prb-band8590":
        return ((L >= 1) & (L <= 2) & preg & three_reb & (p >= 0.85) & (p < 0.90)).values
    if key == "T3-lead1to2-past-band8590":
        return ((L >= 1) & (L <= 2) & preg & pts_ast & (p >= 0.85) & (p < 0.90)).values
    if key == "T3-lead1to2-sideno-band8595":
        return ((L >= 1) & (L <= 2) & preg & side_no & (p >= 0.85)).values
    if key == "T3-lead1to2-b2b-band8595":
        return ((L >= 1) & (L <= 2) & preg & (df["b2b"] == True) & (p >= 0.85)).values
    if key == "T3-lead0to1-prb-band8590":
        return ((L >= 0) & (L <= 1) & preg & three_reb & (p >= 0.85) & (p < 0.90)).values
    if key == "T3-lead1to2-sr-band8595":
        return ((L >= 1) & (L <= 2) & preg & (sr > 0.001) & (sr < 0.5) & (p >= 0.85)).values
    if key == "T3-lead1to2-l5low-band8595":
        return ((L >= 1) & (L <= 2) & preg & (l5 < 25) & (p >= 0.85)).values
    if key == "T3-prot-prb-band8595":
        return (prot & three_reb & (p >= 0.85)).values
    if key == "T3-prot-past-band8595":
        return (prot & pts_ast & (p >= 0.85)).values
    if key == "T3-prot-sideno-band8595":
        return (prot & side_no & (p >= 0.85)).values
    if key == "T3-live-prb-band8085":
        return (live & three_reb & (p < 0.85)).values
    if key == "T3-live-pts-band8595":
        return (live & (mt == "prop_pts") & (p >= 0.85)).values
    if key == "T3-live-sideno-band9095":
        return (live & side_no & (p >= 0.90)).values
    if key == "T3-sr-band8085-prb":
        return ((sr > 0.001) & (sr < 0.5) & (p < 0.85) & three_reb).values
    if key == "T3-sr-band8085-sideno":
        return ((sr > 0.001) & (sr < 0.5) & (p < 0.85) & side_no).values
    if key == "T3-sr-band8590-past":
        return ((sr > 0.001) & (sr < 0.5) & (p >= 0.85) & (p < 0.90) & pts_ast).values
    if key == "T3-gap2-prb-band8590":
        return ((gap >= 0.02) & three_reb & (p >= 0.85) & (p < 0.90)).values
    if key == "T3-gapneg2-past-band8590":
        return ((gap <= -0.02) & pts_ast & (p >= 0.85) & (p < 0.90)).values
    if key == "T3-model8085-band9295-prb":
        return ((mp >= 0.80) & (mp < 0.85) & (p >= 0.92) & three_reb).values
    if key == "T3-model8085-band9295-past":
        return ((mp >= 0.80) & (mp < 0.85) & (p >= 0.92) & pts_ast).values
    if key == "T3-model8085-band9295-totals":
        return ((mp >= 0.80) & (mp < 0.85) & (p >= 0.92) & totals).values
    if key == "T3-gap2to5-band8992-prb":
        return ((gap >= 0.02) & (gap < 0.05) & (p >= 0.89) & (p < 0.92) & three_reb).values
    if key == "T3-spread5to8-band8083-reb":
        return (df["abs_spread"].between(5, 8, inclusive="left") & (p < 0.85) & (mt == "prop_reb")).values
    if key == "T3-spreadle4-b2b-band8595":
        return ((sp <= 4) & (df["b2b"] == True) & (p >= 0.85)).values
    if key == "T3-spreadle4-rest3p-props":
        return ((sp <= 4) & (df["rest_days"] >= 3) & props).values
    if key == "T3-spreadle4-live-band8595":
        return ((sp <= 4) & live & (p >= 0.85)).values
    if key == "T3-spreadle4-sideno-band8590":
        return ((sp <= 4) & side_no & (p >= 0.85) & (p < 0.90)).values
    if key == "T3-hour2123-b2b-band8595":
        return ((df["placed_et_hour"] >= 21) & (df["placed_et_hour"] <= 23) &
                (df["b2b"] == True) & (p >= 0.85)).values
    if key == "T3-hour1820-props-band8595":
        return ((df["placed_et_hour"] >= 18) & (df["placed_et_hour"] <= 20) &
                props & (p >= 0.85)).values
    if key == "T3-mpdefnone-totals-band9095":
        return (df["mp"].isna() & totals & (p >= 0.90)).values
    if key == "T3-mpdefcalonly-props-band8595":
        return ((df["f_mpdef"] == "cal_only") & props & (p >= 0.85)).values
    if key == "T3-calmod2p-props-band8595":
        return (((df["cal_p"] - df["model_p"]) >= 0.02) & props & (p >= 0.85)).values
    if key == "T3-injury-props-band8595":
        return ((df["injury_status"].notna()) & props & (p >= 0.85)).values
    if key == "T3-projgap2-props-band8595":
        return (((df["proj_min_logged"] - l5) >= 2) & props & (p >= 0.85)).values
    if key == "T3-rest3-props-band8595":
        return ((df["rest_days"] == 3) & props & (p >= 0.85)).values
    if key == "T3-rest4p-sideno-band8595":
        return ((df["rest_days"] >= 4) & side_no & (p >= 0.85)).values
    # prior R2 top candidates (red-team only, NOT re-selected)
    if key == "RT-lead1to2":
        return ((L >= 1) & (L <= 2) & preg).values
    if key == "RT-lead60to90":
        return ((L > 1) & (L <= 1.5) & preg).values
    if key == "RT-lead90to120":
        return ((L > 1.5) & (L <= 2) & preg).values
    if key == "RT-lead2to3":
        return ((L > 2) & (L <= 3) & preg).values
    if key == "RT-lead3to4":
        return ((L > 3) & (L <= 4) & preg).values
    if key == "RT-lead1to2-props":
        return ((L >= 1) & (L <= 2) & preg & props).values
    if key == "RT-lead1to2-games":
        return ((L >= 1) & (L <= 2) & preg & ~props).values
    if key == "RT-lead1to2-dec":
        return ((L >= 1) & (L <= 2) & preg & (df["placed_date"] >= "2026-12-01")).values
    if key == "RT-lead1to2-nov":
        return ((L >= 1) & (L <= 2) & preg & (df["placed_date"] < "2026-12-01")).values
    if key == "RT-lead1to2-livecheck":
        return ((L >= 1) & (L <= 2) & live).values
    if key == "RT-sr-sometimes":
        return f_sr
    if key == "RT-sr-props":
        return (((sr > 0.001) & (sr < 0.5) & props).values)
    if key == "RT-sr-games":
        return (((sr > 0.001) & (sr < 0.5) & ~props).values)
    if key == "RT-sr-dec":
        return (((sr > 0.001) & (sr < 0.5) & (df["placed_date"] >= "2026-12-01")).values)
    if key == "RT-prot":
        return f_prot
    if key == "RT-prot-dec2127":
        return (prot & (df["placed_date"] >= "2026-12-21")).values
    if key == "RT-unprot-dec2127":
        return ((~prot) & (df["placed_date"] >= "2026-12-21")).values
    if key == "RT-prot-prb-band8595":
        return (prot & three_reb & (p >= 0.85)).values
    if key == "RT-unprot-prb-band8595":
        return ((~prot) & three_reb & (p >= 0.85)).values
    if key == "RT-prot-totals-band8595":
        return (prot & totals & (p >= 0.85)).values
    if key == "RT-unprot-totals-band8595":
        return ((~prot) & totals & (p >= 0.85)).values
    if key == "RT-prot-pts-band8595":
        return (prot & (mt == "prop_pts") & (p >= 0.85)).values
    if key == "RT-unprot-pts-band8595":
        return ((~prot) & (mt == "prop_pts") & (p >= 0.85)).values
    if key == "RT-live":
        return f_live
    if key == "RT-live-pregame":
        return preg.values
    if key == "RT-ntix6p":
        return (df["n_tickets"] >= 6).values
    if key == "RT-ntix1":
        return (df["n_tickets"] == 1).values
    if key == "RT-keep1":
        return prior_mask(df, "keep_band92_95_model80_85")
    if key == "RT-keep2":
        return prior_mask(df, "keep_band89_92_gap2_5c")
    if key == "RT-keep1-dec":
        return (prior_mask(df, "keep_band92_95_model80_85") &
                (df["placed_date"] >= "2026-12-01").values)
    if key == "RT-keep1-prb":
        return (prior_mask(df, "keep_band92_95_model80_85") & three_reb.values)
    if key == "RT-keep1-past-tot-other":
        return (prior_mask(df, "keep_band92_95_model80_85") & (~three_reb).values)
    if key == "RT-missing-model":
        return df["mp"].isna().values
    if key == "RT-missing-model-totals":
        return (df["mp"].isna() & totals).values
    if key == "RT-missing-model-other":
        return (df["mp"].isna() & ~totals).values
    if key == "RT-model-lt80":
        return f_mp80
    if key == "RT-model8085":
        return ((mp >= 0.80) & (mp < 0.85)).values
    if key == "RT-model9095":
        return f_mp9095
    if key == "RT-band8085":
        return f_band85
    if key == "RT-band8085-nonptsast":
        return ((p < 0.85) & (~pts_ast)).values
    if key == "RT-prop-ptast":
        return f_ptast
    if key == "RT-composite-kept":
        return ~(f_prot | f_sr | f_live | f_mp80 | f_ptast | f_band85 | f_mp9095 | f_spread)
    if key == "RT-composite-dropped":
        return (f_prot | f_sr | f_live | f_mp80 | f_ptast | f_band85 | f_mp9095 | f_spread)
    raise KeyError(key)


PRED_RULES = [
    # baseline / composites (formal new family, frozen / scored on holdout)
    ("C-prot-or-ptast", "keep NOT (prot OR prop_pts OR prop_ast)", "composite"),
    ("C-prot-ptast-spread", "keep NOT (prot OR prop_pts/ast OR spread)", "composite"),
    ("C-prot-ptast-live", "keep NOT (prot OR prop_pts/ast OR live)", "composite"),
    ("C-prot-ptast-mp80", "keep NOT (prot OR prop_pts/ast OR mp<80)", "composite"),
    ("C-prot-ptast-spread-live", "keep NOT (prot OR prop_pts/ast OR spread OR live)", "composite"),
    ("C-ptast-spread", "keep NOT (prop_pts/ast OR spread)", "composite"),
    ("C-prot-ptast-spread-live-band85", "keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85)", "composite"),
    ("C-prot-ptast-spread-live-band85-mp80", "keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80)", "composite"),
    ("C-prot-ptast-spread-live-band85-mp80-sr", "keep NOT (prot OR prop_pts/ast OR spread OR live OR band80-85 OR mp<80 OR sr)", "composite"),
    # pre-specified new triples
    ("T3-lead1to2-prb-band8590", "lead 1-2h pregame AND prop_3pt/reb AND price 85-90", "triple"),
    ("T3-lead1to2-past-band8590", "lead 1-2h pregame AND prop_pts/ast AND price 85-90", "triple"),
    ("T3-lead1to2-sideno-band8595", "lead 1-2h pregame AND side=no AND price>=85", "triple"),
    ("T3-lead1to2-b2b-band8595", "lead 1-2h pregame AND b2b AND price>=85", "triple"),
    ("T3-lead0to1-prb-band8590", "lead 0-1h pregame AND prop_3pt/reb AND price 85-90", "triple"),
    ("T3-lead1to2-sr-band8595", "lead 1-2h pregame AND start_rate sometimes AND price>=85", "triple"),
    ("T3-lead1to2-l5low-band8595", "lead 1-2h pregame AND l5 min<25 AND price>=85", "triple"),
    ("T3-prot-prb-band8595", "prot AND prop_3pt/reb AND price>=85", "triple"),
    ("T3-prot-past-band8595", "prot AND prop_pts/ast AND price>=85", "triple"),
    ("T3-prot-sideno-band8595", "prot AND side=no AND price>=85", "triple"),
    ("T3-live-prb-band8085", "live AND prop_3pt/reb AND price 80-85", "triple"),
    ("T3-live-pts-band8595", "live AND prop_pts AND price>=85", "triple"),
    ("T3-live-sideno-band9095", "live AND side=no AND price>=90", "triple"),
    ("T3-sr-band8085-prb", "start_rate sometimes AND price 80-85 AND prop_3pt/reb", "triple"),
    ("T3-sr-band8085-sideno", "start_rate sometimes AND price 80-85 AND side=no", "triple"),
    ("T3-sr-band8590-past", "start_rate sometimes AND price 85-90 AND prop_pts/ast", "triple"),
    ("T3-gap2-prb-band8590", "gap>=2c AND prop_3pt/reb AND price 85-90", "triple"),
    ("T3-gapneg2-past-band8590", "gap<=-2c AND prop_pts/ast AND price 85-90", "triple"),
    ("T3-model8085-band9295-prb", "mp 80-85 AND price 92-95 AND prop_3pt/reb", "triple"),
    ("T3-model8085-band9295-past", "mp 80-85 AND price 92-95 AND prop_pts/ast", "triple"),
    ("T3-model8085-band9295-totals", "mp 80-85 AND price 92-95 AND totals", "triple"),
    ("T3-gap2to5-band8992-prb", "gap 2-5c AND price 89-92 AND prop_3pt/reb", "triple"),
    ("T3-spread5to8-band8083-reb", "spread 5-8 AND price 80-83 AND prop_reb", "triple"),
    ("T3-spreadle4-b2b-band8595", "spread<=4 AND b2b AND price>=85", "triple"),
    ("T3-spreadle4-rest3p-props", "spread<=4 AND rest 3d+ AND props", "triple"),
    ("T3-spreadle4-live-band8595", "spread<=4 AND live AND price>=85", "triple"),
    ("T3-spreadle4-sideno-band8590", "spread<=4 AND side=no AND price 85-90", "triple"),
    ("T3-hour2123-b2b-band8595", "placed 21-23 ET AND b2b AND price>=85", "triple"),
    ("T3-hour1820-props-band8595", "placed 18-20 ET AND props AND price>=85", "triple"),
    ("T3-mpdefnone-totals-band9095", "mp missing AND totals AND price>=90 (artifact check)", "triple"),
    ("T3-mpdefcalonly-props-band8595", "cal_only AND props AND price>=85", "triple"),
    ("T3-calmod2p-props-band8595", "cal-model>=2c AND props AND price>=85", "triple"),
    ("T3-injury-props-band8595", "injury listed AND props AND price>=85", "triple"),
    ("T3-projgap2-props-band8595", "proj_min-l5>=2 AND props AND price>=85", "triple"),
    ("T3-rest3-props-band8595", "rest 3d AND props AND price>=85", "triple"),
    ("T3-rest4p-sideno-band8595", "rest 4d+ AND side=no AND price>=85", "triple"),
]

# diagnostics not in formal BH family
REDTEAM_RULES = [
    ("B-baseline", "overall NBA 80-95 discovery"),
    ("B-nov", "overall Nov"),
    ("B-dec", "overall Dec"),
    ("RT-lead1to2", "lead 1-2h pregame"),
    ("RT-lead60to90", "lead 1-1.5h pregame"),
    ("RT-lead90to120", "lead 1.5-2h pregame"),
    ("RT-lead2to3", "lead 2-3h pregame"),
    ("RT-lead3to4", "lead 3-4h pregame"),
    ("RT-lead1to2-props", "lead 1-2h props"),
    ("RT-lead1to2-games", "lead 1-2h game lines"),
    ("RT-lead1to2-dec", "lead 1-2h Dec only"),
    ("RT-lead1to2-nov", "lead 1-2h Nov only"),
    ("RT-lead1to2-livecheck", "lead 1-2h & live"),
    ("RT-sr-sometimes", "start_rate sometimes"),
    ("RT-sr-props", "start_rate sometimes props"),
    ("RT-sr-games", "start_rate sometimes games"),
    ("RT-sr-dec", "start_rate sometimes Dec only"),
    ("RT-prot", "protected"),
    ("RT-prot-dec2127", "prot Dec21-27"),
    ("RT-unprot-dec2127", "unprot Dec21-27"),
    ("RT-prot-prb-band8595", "prot prop_3pt/reb price>=85"),
    ("RT-unprot-prb-band8595", "unprot prop_3pt/reb price>=85"),
    ("RT-prot-totals-band8595", "prot totals price>=85"),
    ("RT-unprot-totals-band8595", "unprot totals price>=85"),
    ("RT-prot-pts-band8595", "prot prop_pts price>=85"),
    ("RT-unprot-pts-band8595", "unprot prop_pts price>=85"),
    ("RT-live", "live/after start"),
    ("RT-live-pregame", "pregame"),
    ("RT-ntix6p", "n_tickets 6+"),
    ("RT-ntix1", "n_tickets 1"),
    ("RT-keep1", "prior keep1 price 92-95 & mp 80-85"),
    ("RT-keep2", "prior keep2 price 89-92 & gap 2-5c"),
    ("RT-keep1-dec", "prior keep1 Dec only"),
    ("RT-keep1-prb", "prior keep1 prop_3pt/reb"),
    ("RT-keep1-past-tot-other", "prior keep1 other markets"),
    ("RT-missing-model", "mp missing"),
    ("RT-missing-model-totals", "mp missing & totals"),
    ("RT-missing-model-other", "mp missing & not totals"),
    ("RT-model-lt80", "mp<80"),
    ("RT-model8085", "mp 80-85"),
    ("RT-model9095", "mp 90-95"),
    ("RT-band8085", "band 80-85"),
    ("RT-band8085-nonptsast", "band 80-85 excl pts/ast"),
    ("RT-prop-ptast", "prop_pts/ast"),
    ("RT-composite-kept", "prior all-8 avoid composite kept"),
    ("RT-composite-dropped", "prior all-8 avoid composite dropped"),
]
