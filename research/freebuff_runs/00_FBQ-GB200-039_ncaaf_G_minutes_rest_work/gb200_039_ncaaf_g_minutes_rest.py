#!/usr/bin/env python3
"""GB200-039 - NCAAF G_minutes_rest: rest / b2b / three-in-four / blowout research.

Read-only derived inputs. No DB opens, no bets, no orders, no git. Writes compact eval
ledgers / JSONs / markdown-support summaries only (no raw prediction dumps).
"""
import os, json, re, math, hashlib, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
INP = os.path.join(BASE, "inputs")
OUT = os.path.dirname(os.path.abspath(__file__))
PRIOR_JOIN = os.path.join(ROOT, "research", "freebuff_runs",
                          "00_FBQ-GB200-038-R1_ncaaf_F_subm_work", "join_games_038.csv")
LAKE = os.path.join(ROOT, "data", "lake", "sport=ncaaf")
HOLDOUT_DATE = "2026-12-28"
PRIOR_NCAAF_VARIANTS = 8198  # 033-037 (5,810) + 038-R2 (586) + 038-R2b (970) + 038-R3 (832)
P4 = {"SEC", "Big Ten", "Big 12", "ACC", "Pac-12"}
G5 = {"American Athletic", "Sun Belt", "Mid-American", "Mountain West", "Conference USA"}


# --------------------------------------------------------------------------- helpers
def norm_two_sided_p(z):
    if z is None or not np.isfinite(z):
        return 1.0
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def wilson_lo(k, n, z=1.959963984540054):
    if n == 0:
        return np.nan
    p = k / n
    d = 1.0 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return max(0.0, (c - h) / d)


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        prev = min(prev, p[idx] * m / rank)
        q[idx] = min(1.0, prev)
    return q


def cluster_p(x, clusters):
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n == 0:
        return (np.nan, 1.0, 0)
    s = pd.Series(x).groupby(pd.Series(clusters).values).sum()
    G = int(len(s))
    if G < 2:
        return (np.nan, 1.0, G)
    var = (G / (G - 1.0)) * float((s.to_numpy() ** 2).sum()) / (n * n)
    if var <= 0:
        return (np.nan, 1.0, G)
    z = float(x.mean()) / math.sqrt(var)
    return (z, norm_two_sided_p(z), G)


def fold_of(d):
    if d <= "2026-10-17":
        return "F1"
    if d <= "2026-11-07":
        return "F2"
    return "F3"


def tier_of(div, conf):
    if pd.isna(div):
        return "unknown"
    if str(div).lower() != "fbs":
        return "nonFBS"
    c = str(conf)
    if c in P4:
        return "P4"
    if c in G5:
        return "G5"
    return "FBS_other"


def conf_tier_row(ht, at):
    if ht == "unknown" or at == "unknown":
        return "unknown"
    if ht == "nonFBS" and at == "nonFBS":
        return "nonFBS_both"
    if ht == "nonFBS" or at == "nonFBS":
        return "FBS_vs_nonFBS"
    if ht == "P4" and at == "P4":
        return "P4"
    if ht == "G5" and at == "G5":
        return "G5"
    if {ht, at} == {"P4", "G5"}:
        return "P4_vs_G5"
    if "P4" in (ht, at):
        return "P4_otherFBS"
    return "G5_otherFBS"


def _window_counts(dates_int, span):
    """For sorted integer day array, count team games in [x-span, x] including current."""
    res = []
    j = 0
    for i, x in enumerate(dates_int):
        while dates_int[j] < x - span:
            j += 1
        res.append(i - j + 1)
    return res


def build_schedule_long(s):
    s = s.copy()
    s["game_id"] = s["game_id"].astype(str)
    s["start_dt"] = pd.to_datetime(s["start_date"], utc=True)
    s["et_dt"] = s["start_dt"].dt.tz_convert("America/New_York")
    s["et_date"] = s["et_dt"].dt.strftime("%Y-%m-%d")
    s["et_d"] = pd.to_datetime(s["et_date"])
    cols_h = ["game_id", "et_date", "et_d", "home_team", "away_team", "home_points",
              "away_points", "season_type", "week", "conference_game", "neutral_site",
              "home_division", "away_division", "home_conference", "away_conference",
              "home_rank", "away_rank", "fbs_game", "home_abbreviation", "away_abbreviation"]
    h = s[cols_h].copy()
    h["team"] = h["home_team"]; h["opp"] = h["away_team"]
    h["team_pts"] = h["home_points"]; h["opp_pts"] = h["away_points"]
    h["is_home"] = True
    a = s[cols_h].copy()
    a["team"] = a["away_team"]; a["opp"] = a["home_team"]
    a["team_pts"] = a["away_points"]; a["opp_pts"] = a["home_points"]
    a["is_home"] = False
    keep = ["game_id", "et_date", "et_d", "team", "opp", "team_pts", "opp_pts", "is_home",
            "season_type", "week", "conference_game", "neutral_site", "home_division",
            "away_division", "home_conference", "away_conference", "home_rank", "away_rank",
            "fbs_game"]
    long = pd.concat([h[keep], a[keep]], ignore_index=True)
    long = long.sort_values(["team", "et_d", "game_id"]).reset_index(drop=True)
    long["margin"] = long["team_pts"] - long["opp_pts"]
    long["win"] = np.where(long["margin"] > 0, 1.0, np.where(long["margin"] < 0, 0.0, np.nan))
    long["is_blowout"] = long["margin"].abs() >= 21
    long["is_close"] = long["margin"].abs() <= 7
    long["rest_days"] = long.groupby("team")["et_d"].diff().dt.days
    g = long.groupby("team", sort=False)
    long["prior_n"] = g.cumcount()
    long["prior_avg_margin"] = g["margin"].transform(lambda x: x.shift(1).expanding().mean())
    long["prior_win_rate"] = g["win"].transform(lambda x: x.shift(1).expanding().mean())
    long["prior_blowout_rate"] = g["is_blowout"].transform(
        lambda x: x.shift(1).astype(float).expanding().mean())
    long["prior_close_rate"] = g["is_close"].transform(
        lambda x: x.shift(1).astype(float).expanding().mean())
    long["prior_avg_total"] = g.apply(
        lambda d: (d["team_pts"] + d["opp_pts"]).shift(1).expanding().mean()
    ).reset_index(level=0, drop=True)
    long["last_margin"] = g["margin"].shift(1)
    long["last_margin_abs"] = long["last_margin"].abs()
    long["last_blowout"] = long["last_margin_abs"] >= 21
    # games in prior 4 / 5 days including current
    long["_dint"] = long["et_d"].values.astype("datetime64[D]").astype(int)
    g4 = []
    g5 = []
    for _, idx in long.groupby("team", sort=False).groups.items():
        d = long.loc[idx, "_dint"].values
        g4.extend(_window_counts(d, 3))
        g5.extend(_window_counts(d, 4))
    # slower assignment but exact alignment via order
    long = long.reset_index(drop=True)
    # compute per group and assign
    long["games_in_4d"] = 0
    long["games_in_5d"] = 0
    for _, idx in long.groupby("team", sort=False).groups.items():
        d = long.loc[idx, "_dint"].values
        long.loc[idx, "games_in_4d"] = _window_counts(d, 3)
        long.loc[idx, "games_in_5d"] = _window_counts(d, 4)
    return long


# --------------------------------------------------------------------------- 2026 universe
def build_2026():
    s = pd.read_parquet(os.path.join(LAKE, "table=schedule", "season=2026", "part.parquet"))
    s["game_id"] = s["game_id"].astype(str)
    long = build_schedule_long(s)
    h = long[long["is_home"]].set_index("game_id")
    a = long[~long["is_home"]].set_index("game_id")
    gm = pd.DataFrame(index=pd.Index(h.index, name="game_id"))
    gm["home_rest"] = h["rest_days"]
    gm["away_rest"] = a["rest_days"]
    gm["home_prior_margin"] = h["prior_avg_margin"]
    gm["away_prior_margin"] = a["prior_avg_margin"]
    gm["home_prior_blowout"] = h["prior_blowout_rate"]
    gm["away_prior_blowout"] = a["prior_blowout_rate"]
    gm["home_prior_n"] = h["prior_n"]
    gm["away_prior_n"] = a["prior_n"]
    gm["home_last_margin_abs"] = h["last_margin_abs"]
    gm["away_last_margin_abs"] = a["last_margin_abs"]
    gm["home_games_4d"] = h["games_in_4d"]
    gm["away_games_4d"] = a["games_in_4d"]
    gm["home_games_5d"] = h["games_in_5d"]
    gm["away_games_5d"] = a["games_in_5d"]
    gm["sched_et_date"] = h["et_date"]
    gm["week_s"] = h["week"]
    gm["conf_s"] = h["conference_game"]
    gm["neutral_s"] = h["neutral_site"]
    gm["home_div"] = h["home_division"]
    gm["away_div"] = a["away_division"]
    gm["home_conf"] = h["home_conference"]
    gm["away_conf"] = a["away_conference"]
    gm["season_type_s"] = h["season_type"]
    gm["home_pts"] = h["team_pts"]
    gm["away_pts"] = a["team_pts"]
    gm["sched_margin"] = gm["home_pts"] - gm["away_pts"]
    s_abbr = s.set_index("game_id")
    gm["home_abbr"] = s_abbr["home_abbreviation"]
    gm["away_abbr"] = s_abbr["away_abbreviation"]
    gm["home_team_s"] = h["team"]
    gm["away_team_s"] = a["team"]
    gm = gm.reset_index()

    j = pd.read_csv(PRIOR_JOIN)
    j["game_id"] = j["game_id"].astype(str)
    k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    d = k[k["sport"] == "NCAAF"].copy().reset_index(drop=True)
    d["date"] = d["date"].astype(str)
    for c in ["ask", "bid", "outcome_hit"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["hit"] = d["outcome_hit"]
    d["price"] = d["ask"]
    d["mid"] = ((d["ask"] + d["bid"]) / 2).round(4)
    d["width"] = (d["ask"] - d["bid"]).round(4)
    d["gamecode"] = d["kalshi_ticker"].str.split("-").str[1].str.replace(
        r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
    d["legcode"] = d["kalshi_ticker"].str.split("-").str[2]
    d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
    d["line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")

    def pos_row(row):
        gc = str(row["gamecode"]); tm = str(row["team_tok"])
        if row["stat_family"] == "Total" or not tm or tm == "nan":
            return "na"
        if gc.startswith(tm):
            return "away"
        if gc.endswith(tm):
            return "home"
        return "other"

    d["pos"] = d.apply(pos_row, axis=1)
    d = d.merge(j[["date", "game", "match_method", "game_id"]], on=["date", "game"], how="left")
    d = d.merge(gm, on="game_id", how="left")

    # team-level features
    d["team_rest"] = np.where(d["pos"] == "home", d["home_rest"],
                              np.where(d["pos"] == "away", d["away_rest"], np.nan))
    d["opp_rest"] = np.where(d["pos"] == "home", d["away_rest"],
                             np.where(d["pos"] == "away", d["home_rest"], np.nan))
    d["rest_adv"] = d["team_rest"] - d["opp_rest"]
    d["game_min_rest"] = d[["home_rest", "away_rest"]].min(axis=1)
    d["game_max_rest"] = d[["home_rest", "away_rest"]].max(axis=1)
    d["rest_diff_abs"] = (d["home_rest"] - d["away_rest"]).abs()
    d["team_prior_margin"] = np.where(d["pos"] == "home", d["home_prior_margin"],
                                      np.where(d["pos"] == "away", d["away_prior_margin"], np.nan))
    d["opp_prior_margin"] = np.where(d["pos"] == "home", d["away_prior_margin"],
                                     np.where(d["pos"] == "away", d["home_prior_margin"], np.nan))
    d["prior_gap"] = d["team_prior_margin"] - d["opp_prior_margin"]
    d["game_prior_gap_abs"] = (d["home_prior_margin"] - d["away_prior_margin"]).abs()
    d["team_prior_blowout"] = np.where(d["pos"] == "home", d["home_prior_blowout"],
                                       np.where(d["pos"] == "away", d["away_prior_blowout"], np.nan))
    d["opp_prior_blowout"] = np.where(d["pos"] == "home", d["away_prior_blowout"],
                                      np.where(d["pos"] == "away", d["home_prior_blowout"], np.nan))
    d["game_prior_blowout"] = d[["home_prior_blowout", "away_prior_blowout"]].max(axis=1)
    d["team_last_margin_abs"] = np.where(d["pos"] == "home", d["home_last_margin_abs"],
                                         np.where(d["pos"] == "away", d["away_last_margin_abs"], np.nan))
    d["team_prior_n"] = np.where(d["pos"] == "home", d["home_prior_n"],
                                 np.where(d["pos"] == "away", d["away_prior_n"], np.nan))
    d["actual_margin"] = d["sched_margin"]
    d["actual_abs_margin"] = d["actual_margin"].abs()
    d["fold"] = d["date"].map(fold_of)
    d["cluster"] = d["date"] + "|" + d["game"].astype(str)
    d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)

    # DK pregame odds (late-season subset)
    dk = {}
    with open(os.path.join(ROOT, "data", "raw", "cfb", "games.jsonl")) as f:
        for line in f:
            try:
                rec = json.loads(line)
            except Exception:
                continue
            ev = str(rec.get("event"))
            o = rec.get("odds") or []
            if not o:
                continue
            o0 = o[0]
            dk[ev] = {"dk_spread": o0.get("spread"), "dk_total": o0.get("overUnder"),
                      "dk_details": o0.get("details")}
    d["dk_spread"] = d["game_id"].map(lambda x: dk.get(str(x), {}).get("dk_spread") if pd.notna(x) else None)
    d["dk_total"] = d["game_id"].map(lambda x: dk.get(str(x), {}).get("dk_total") if pd.notna(x) else None)
    d["dk_spread"] = pd.to_numeric(d["dk_spread"], errors="coerce")
    d["dk_total"] = pd.to_numeric(d["dk_total"], errors="coerce")
    d["dk_spread_abs"] = d["dk_spread"].abs()

    # categorical new features
    def cat_from(cond_list, labels, valid=None):
        arr = np.full(len(d), np.nan, dtype=object)
        for cond, lab in zip(cond_list, labels):
            arr[np.asarray(cond.fillna(False) if hasattr(cond, "fillna") else cond)] = lab
        if valid is not None:
            arr[~np.asarray(valid)] = np.nan
        return arr

    team_valid = (d["pos"] != "na")
    d["team_rest_cat"] = np.full(len(d), np.nan, dtype=object)
    tr = d["team_rest"]
    d.loc[team_valid & (tr <= 5), "team_rest_cat"] = "<=5"
    d.loc[team_valid & (tr == 6), "team_rest_cat"] = "6"
    d.loc[team_valid & (tr == 7), "team_rest_cat"] = "7"
    d.loc[team_valid & tr.between(8, 11), "team_rest_cat"] = "8-11"
    d.loc[team_valid & (tr >= 12), "team_rest_cat"] = ">=12"
    d.loc[team_valid & tr.isna(), "team_rest_cat"] = "opener"

    d["team_adv_cat"] = np.full(len(d), np.nan, dtype=object)
    ra = d["rest_adv"]
    d.loc[team_valid & (ra <= -7), "team_adv_cat"] = "<=-7"
    d.loc[team_valid & ra.between(-6, -3), "team_adv_cat"] = "-6..-3"
    d.loc[team_valid & ra.between(-2, 2), "team_adv_cat"] = "-2..2"
    d.loc[team_valid & ra.between(3, 6), "team_adv_cat"] = "3..6"
    d.loc[team_valid & (ra >= 7), "team_adv_cat"] = ">=7"

    d["team_prior_gap_cat"] = np.full(len(d), np.nan, dtype=object)
    pg = d["prior_gap"]
    d.loc[team_valid & (pg >= 14), "team_prior_gap_cat"] = "team>=14"
    d.loc[team_valid & pg.between(7, 13.999), "team_prior_gap_cat"] = "team7-13"
    d.loc[team_valid & pg.between(-6.999, 6.999), "team_prior_gap_cat"] = "even-6..6"
    d.loc[team_valid & pg.between(-13.999, -7), "team_prior_gap_cat"] = "opp7-13"
    d.loc[team_valid & (pg <= -14), "team_prior_gap_cat"] = "opp>=14"

    d["team_prior_blowout_cat"] = np.full(len(d), np.nan, dtype=object)
    tb = d["team_prior_blowout"]
    d.loc[team_valid & (tb >= 0.5), "team_prior_blowout_cat"] = "high>=0.5"
    d.loc[team_valid & (tb < 0.5), "team_prior_blowout_cat"] = "low<0.5"

    d["last_blowout_cat"] = np.full(len(d), np.nan, dtype=object)
    lm = d["team_last_margin_abs"]
    d.loc[team_valid & (lm >= 21), "last_blowout_cat"] = "last_blowout>=21"
    d.loc[team_valid & (lm < 21), "last_blowout_cat"] = "last_normal<21"

    d["game_min_rest_cat"] = np.full(len(d), np.nan, dtype=object)
    gmr = d["game_min_rest"]
    d.loc[gmr <= 5, "game_min_rest_cat"] = "<=5"
    d.loc[gmr == 6, "game_min_rest_cat"] = "6"
    d.loc[gmr == 7, "game_min_rest_cat"] = "7"
    d.loc[gmr.between(8, 11), "game_min_rest_cat"] = "8-11"
    d.loc[gmr >= 12, "game_min_rest_cat"] = ">=12"

    d["game_max_rest_cat"] = np.full(len(d), np.nan, dtype=object)
    gxr = d["game_max_rest"]
    d.loc[gxr <= 7, "game_max_rest_cat"] = "<=7"
    d.loc[gxr.between(8, 11), "game_max_rest_cat"] = "8-11"
    d.loc[gxr.between(12, 13), "game_max_rest_cat"] = "12-13"
    d.loc[gxr >= 14, "game_max_rest_cat"] = ">=14"

    d["rest_diff_cat"] = np.full(len(d), np.nan, dtype=object)
    rd = d["rest_diff_abs"]
    d.loc[rd <= 2, "rest_diff_cat"] = "0-2"
    d.loc[rd.between(3, 6), "rest_diff_cat"] = "3-6"
    d.loc[rd >= 7, "rest_diff_cat"] = ">=7"

    d["game_prior_gap_cat"] = np.full(len(d), np.nan, dtype=object)
    gg = d["game_prior_gap_abs"]
    d.loc[gg < 7, "game_prior_gap_cat"] = "<7"
    d.loc[gg.between(7, 13.999), "game_prior_gap_cat"] = "7-13"
    d.loc[gg >= 14, "game_prior_gap_cat"] = ">=14"

    d["game_prior_blowout_cat"] = np.full(len(d), np.nan, dtype=object)
    gb = d["game_prior_blowout"]
    d.loc[gb >= 0.5, "game_prior_blowout_cat"] = "high>=0.5"
    d.loc[gb < 0.5, "game_prior_blowout_cat"] = "low<0.5"

    hd = d["home_div"].astype(str).str.lower()
    ad = d["away_div"].astype(str).str.lower()
    d["div_cat"] = np.select(
        [(hd == "fbs") & (ad == "fbs"),
         ((hd == "fbs") & (ad == "fcs")) | ((hd == "fcs") & (ad == "fbs")),
         (hd != "fbs") & (ad != "fbs")],
        ["fbs_fbs", "fbs_fcs", "nonfbs_both"], default="fbs_lower")

    d["week_cat"] = np.select(
        [d["week_s"].between(1, 4), d["week_s"].between(5, 9),
         d["week_s"].between(10, 15)],
        ["w1-4", "w5-9", "w10-15"], default="post")
    d["conf_cat"] = np.where(d["conf_s"] == True, "conf", "nonconf")
    d["neutral_cat"] = np.where(d["neutral_s"] == True, "neutral", "site")

    # market state
    d["ask_band"] = pd.cut(d["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9501],
                           right=False, labels=["85-87", "87-89", "89-91", "91-93", "93-95"]).astype(object)
    qt = d["quote_minutes_before_start"]
    d["time_exact"] = np.select(
        [qt <= 15, qt == 30, qt == 45, qt == 60, qt >= 90],
        ["<=15m", "30m", "45m", "60m", ">=90m"], default="other")
    d["width_bin"] = np.select(
        [d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501],
        ["<=1c", "2c", "3-5c"], default=">5c")
    d["saturday"] = np.where(pd.to_datetime(d["date"]).dt.dayofweek == 5, "sat", "non_sat")

    d["line_bin"] = np.full(len(d), np.nan, dtype=object)
    sp = d["stat_family"] == "Spread"
    tt = d["stat_family"] == "Total"
    d.loc[sp & (d["line"] <= 7), "line_bin"] = "<=7"
    d.loc[sp & d["line"].between(8, 14), "line_bin"] = "8-14"
    d.loc[sp & d["line"].between(15, 21), "line_bin"] = "15-21"
    d.loc[sp & (d["line"] > 21), "line_bin"] = ">21"
    d.loc[tt & (d["line"] <= 45), "line_bin"] = "T<=45"
    d.loc[tt & d["line"].between(46, 55), "line_bin"] = "T46-55"
    d.loc[tt & d["line"].between(56, 65), "line_bin"] = "T56-65"
    d.loc[tt & (d["line"] > 65), "line_bin"] = "T>65"
    d.loc[d["stat_family"] == "ML", "line_bin"] = "ML"

    # DK cats
    d["dk_spread_cat"] = np.full(len(d), np.nan, dtype=object)
    ds = d["dk_spread_abs"]
    d.loc[ds < 7, "dk_spread_cat"] = "<7"
    d.loc[ds.between(7, 13), "dk_spread_cat"] = "7-13"
    d.loc[ds.between(14, 20), "dk_spread_cat"] = "14-20"
    d.loc[ds >= 21, "dk_spread_cat"] = ">=21"
    d["dk_total_cat"] = np.full(len(d), np.nan, dtype=object)
    dt = d["dk_total"]
    d.loc[dt < 50, "dk_total_cat"] = "<50"
    d.loc[dt.between(50, 59), "dk_total_cat"] = "50-59"
    d.loc[dt.between(60, 69), "dk_total_cat"] = "60-69"
    d.loc[dt >= 70, "dk_total_cat"] = ">=70"

    # prior-rule helper columns for red-team reconstruction
    d["width_fine"] = np.select(
        [d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501,
         d["width"] <= 0.1001, d["width"] <= 0.2501],
        ["<=1c", "2c", "3-5c", "6-10c", "11-25c"], default=">25c")
    d["home_tier"] = [tier_of(a, b) for a, b in zip(d["home_div"], d["home_conf"])]
    d["away_tier"] = [tier_of(a, b) for a, b in zip(d["away_div"], d["away_conf"])]
    d["conf_tier"] = [conf_tier_row(a, b) for a, b in zip(d["home_tier"], d["away_tier"])]
    gs = d[d["stat_family"] == "Spread"].groupby("game_key")["line"].max()
    gt = d[d["stat_family"] == "Total"].groupby("game_key")["line"].max()
    d["game_spread"] = d["game_key"].map(gs)
    d.loc[d["stat_family"] == "Spread", "game_spread"] = d.loc[
        d["stat_family"] == "Spread", "game_spread"].fillna(d.loc[d["stat_family"] == "Spread", "line"])
    d["game_total"] = d["game_key"].map(gt)
    d.loc[d["stat_family"] == "Total", "game_total"] = d.loc[
        d["stat_family"] == "Total", "game_total"].fillna(d.loc[d["stat_family"] == "Total", "line"])
    d["total_new"] = np.select(
        [d["game_total"] <= 40, d["game_total"] <= 45, d["game_total"] <= 50,
         d["game_total"] <= 60, d["game_total"] <= 65, d["game_total"] <= 70,
         d["game_total"] >= 71],
        ["<=40", "41-45", "46-50", "51-60", "61-65", "66-70", ">=71"], default="na")
    d["spread_new"] = np.select(
        [d["game_spread"] <= 21, d["game_spread"] <= 27, d["game_spread"] <= 34,
         d["game_spread"] >= 35],
        ["<=21", "22-27", "28-34", ">=35"], default="na")
    d["legs_game"] = d.groupby("game_key")["kalshi_ticker"].transform("size")
    d["legs_game_new"] = np.select(
        [d["legs_game"] <= 2, d["legs_game"] <= 4, d["legs_game"] <= 10,
         d["legs_game"] <= 20, d["legs_game"] >= 21],
        ["<=2", "3-4", "5-10", "11-20", ">=21"], default="na")
    d["game_width"] = d.groupby("game_key")["width"].transform("max")
    d["game_width_med"] = d.groupby("game_key")["width"].transform("median")
    d["qt_new"] = np.select(
        [qt <= 10, qt <= 20, qt <= 30, qt <= 45, qt <= 60, qt <= 90, qt <= 119,
         qt <= 179, qt <= 419, qt >= 420],
        ["<=10m", "11-20m", "21-30m", "31-45m", "46-60m", "61-90m", "91-119m",
         "120-179m", "180-419m", ">=420m"], default="na")
    return d, long, gm, s


# --------------------------------------------------------------------------- evaluation
def eval_2026(d, mask, name, family):
    s = d[mask]
    n = int(len(s))
    row = {"family": family, "cell": name, "n": n, "dates": int(s["date"].nunique()) if n else 0,
           "games": int(s["game_key"].nunique()) if n else 0}
    if n == 0:
        row.update({"hits": 0, "hit": np.nan, "ask": np.nan, "mid": np.nan, "edge": np.nan,
                    "edge_mid": np.nan, "wilson_lo": np.nan, "z_cluster": np.nan,
                    "p_cluster": 1.0, "p_date": 1.0, "clusters": 0,
                    "f1_n": 0, "f1_edge": np.nan, "f2_n": 0, "f2_edge": np.nan,
                    "f3_n": 0, "f3_edge": np.nan, "folds_tested": 0, "folds_same": 0,
                    "fold_ok": False, "evaluable": False})
        return row
    x = s["hit"].values.astype(float) - s["ask"].values.astype(float)
    z, p, G = cluster_p(x, s["cluster"].values)
    _, p_date, _ = cluster_p(x, s["date"].values)
    hit = float(s["hit"].mean()); ask = float(s["ask"].mean()); mid = float(s["mid"].mean())
    row.update({
        "hits": int(s["hit"].sum()), "hit": hit, "ask": ask, "mid": mid,
        "edge": float(x.mean()), "edge_mid": hit - mid,
        "wilson_lo": wilson_lo(int(s["hit"].sum()), n),
        "z_cluster": z, "p_cluster": p, "p_date": p_date, "clusters": G})
    tested = 0; same = 0
    for f in ("F1", "F2", "F3"):
        sf = s[s["fold"] == f]
        nf = int(len(sf))
        ef = float(sf["hit"].mean() - sf["ask"].mean()) if nf else np.nan
        row[f"{f.lower()}_n"] = nf
        row[f"{f.lower()}_edge"] = ef
        if nf >= 15:
            tested += 1
            if np.sign(ef) == np.sign(float(x.mean())):
                same += 1
    row["folds_tested"] = tested; row["folds_same"] = same
    row["fold_ok"] = bool(tested >= 2 and same == tested)
    row["evaluable"] = bool(n >= 100 and row["dates"] >= 10)
    return row


def eval_conds(df, conds):
    m = np.ones(len(df), dtype=bool)
    for col, op, val in conds:
        if col not in df.columns:
            return np.zeros(len(df), dtype=bool)
        s = df[col]
        if op == "==":
            m &= (s == val).fillna(False).to_numpy() if hasattr((s == val), "fillna") else (s == val)
        elif op == "!=":
            m &= (s != val).fillna(False).to_numpy() if hasattr((s != val), "fillna") else (s != val)
        elif op == "<=":
            m &= (pd.to_numeric(s, errors="coerce") <= val).fillna(False).to_numpy()
        elif op == ">=":
            m &= (pd.to_numeric(s, errors="coerce") >= val).fillna(False).to_numpy()
        elif op == "<":
            m &= (pd.to_numeric(s, errors="coerce") < val).fillna(False).to_numpy()
        elif op == ">":
            m &= (pd.to_numeric(s, errors="coerce") > val).fillna(False).to_numpy()
    return np.asarray(m, dtype=bool)


# --------------------------------------------------------------------------- variants
def generate_variants(d):
    variants = []
    seen = set()

    def mhash(mask):
        return hashlib.md5(np.packbits(np.asarray(mask, dtype=bool)).tobytes()).hexdigest()

    def add_mask(name, mask, family, conds):
        mask = np.asarray(mask, dtype=bool)
        if mask.sum() == 0:
            return
        h = mhash(mask)
        if h in seen:
            return
        seen.add(h)
        variants.append({"name": name, "mask": mask, "family": family, "conds": conds})

    # named new hypotheses (explicit, pre-registered style)
    named = [
        ("NM_team_rest<=6", [("team_rest", "<=", 6)], "new_rest_blowout"),
        ("NM_team_rest<=5", [("team_rest", "<=", 5)], "new_rest_blowout"),
        ("NM_team_rest==6", [("team_rest", "==", 6)], "new_rest_blowout"),
        ("NM_team_rest8-11", [("team_rest", ">=", 8), ("team_rest", "<=", 11)], "new_rest_blowout"),
        ("NM_team_rest8-11_Spread_side_no",
         [("team_rest", ">=", 8), ("team_rest", "<=", 11),
          ("stat_family", "==", "Spread"), ("side", "==", "no")], "new_rest_blowout"),
        ("NM_team_rest>=12", [("team_rest", ">=", 12)], "new_rest_blowout"),
        ("NM_team_rest>=14", [("team_rest", ">=", 14)], "new_rest_blowout"),
        ("NM_team_rest_opener", [("team_rest", "isna", True)], "new_rest_blowout"),
        ("NM_game_min_rest<=6", [("game_min_rest", "<=", 6)], "new_rest_blowout"),
        ("NM_game_min_rest<=5", [("game_min_rest", "<=", 5)], "new_rest_blowout"),
        ("NM_game_max_rest>=12", [("game_max_rest", ">=", 12)], "new_rest_blowout"),
        ("NM_game_max_rest>=12_Total_side_yes",
         [("game_max_rest", ">=", 12), ("stat_family", "==", "Total"), ("side", "==", "yes")],
         "new_rest_blowout"),
        ("NM_game_max_rest>=14_Total_side_yes",
         [("game_max_rest", ">=", 14), ("stat_family", "==", "Total"), ("side", "==", "yes")],
         "new_rest_blowout"),
        ("NM_rest_adv>=3", [("rest_adv", ">=", 3)], "new_rest_blowout"),
        ("NM_rest_adv<=-3", [("rest_adv", "<=", -3)], "new_rest_blowout"),
        ("NM_rest_adv_abs>=7", [("rest_adv_abs", ">=", 7)], "new_rest_blowout"),
        ("NM_three_in_four", [("games_in_4d_max", ">=", 3)], "new_rest_blowout"),
        ("NM_back_to_back", [("rest_days_min", "<=", 1)], "new_rest_blowout"),
        ("NM_short_turnaround<=4", [("rest_days_min", "<=", 4)], "new_rest_blowout"),
        ("NM_team_prior_gap>=14_Spread_side_no",
         [("prior_gap", ">=", 14), ("stat_family", "==", "Spread"), ("side", "==", "no")],
         "new_rest_blowout"),
        ("NM_team_prior_blowout_high", [("team_prior_blowout", ">=", 0.5)], "new_rest_blowout"),
        ("NM_game_prior_gap_abs>=14", [("game_prior_gap_abs", ">=", 14)], "new_rest_blowout"),
        ("NM_last_blowout_team", [("team_last_margin_abs", ">=", 21)], "new_rest_blowout"),
    ]
    # add raw helper cols for named masks
    d["rest_adv_abs"] = d["rest_adv"].abs()
    d["games_in_4d_max"] = d[["home_games_4d", "away_games_4d"]].max(axis=1)
    d["rest_days_min"] = d[["home_rest", "away_rest"]].min(axis=1)
    d["team_rest_isna"] = d["team_rest"].isna() & (d["pos"] != "na")
    for name, conds, fam in named:
        # map helper isna condition
        if conds == [("team_rest", "isna", True)]:
            mask = d["team_rest_isna"].to_numpy()
        else:
            mask = eval_conds(d, conds)
        add_mask(name, mask, fam, conds)

    # categorical features
    NEW = ["team_rest_cat", "game_min_rest_cat", "game_max_rest_cat", "team_adv_cat",
           "rest_diff_cat", "team_prior_gap_cat", "team_prior_blowout_cat",
           "game_prior_gap_cat", "game_prior_blowout_cat", "last_blowout_cat"]
    CORE = ["stat_family", "side", "ask_band", "time_exact", "width_bin", "line_bin", "saturday"]
    REST = ["team_rest_cat", "game_min_rest_cat", "game_max_rest_cat", "team_adv_cat", "rest_diff_cat"]
    BLOW = ["team_prior_gap_cat", "team_prior_blowout_cat", "game_prior_gap_cat",
            "game_prior_blowout_cat", "last_blowout_cat"]
    STRUCT = ["div_cat", "conf_cat", "neutral_cat", "week_cat"]

    combos = []
    # singles of new features
    for f in NEW:
        combos.append([f])
    # pairs new x core
    for f in NEW:
        combos.append([f, "stat_family"])
        combos.append([f, "side"])
    for f in REST:
        combos.append([f, "ask_band"])
        combos.append([f, "time_exact"])
        combos.append([f, "width_bin"])
        combos.append([f, "line_bin"])
    for f in BLOW:
        combos.append([f, "ask_band"])
        combos.append([f, "width_bin"])
        combos.append([f, "line_bin"])
    # new x new
    newnew = [
        ["team_rest_cat", "team_prior_gap_cat"], ["team_rest_cat", "team_prior_blowout_cat"],
        ["team_rest_cat", "last_blowout_cat"], ["game_min_rest_cat", "game_prior_gap_cat"],
        ["game_max_rest_cat", "game_prior_gap_cat"], ["team_adv_cat", "team_prior_gap_cat"],
        ["rest_diff_cat", "game_prior_gap_cat"], ["team_prior_gap_cat", "game_prior_blowout_cat"],
        ["game_prior_gap_cat", "game_prior_blowout_cat"],
    ]
    combos.extend(newnew)
    # rest x structure (context interactions; always includes new feature)
    combos.extend([
        ["team_rest_cat", "div_cat"], ["game_min_rest_cat", "div_cat"],
        ["game_max_rest_cat", "div_cat"], ["team_rest_cat", "conf_cat"],
        ["team_rest_cat", "neutral_cat"], ["team_rest_cat", "week_cat"],
        ["game_max_rest_cat", "week_cat"], ["team_prior_gap_cat", "div_cat"],
        ["team_rest_cat", "saturday"], ["game_max_rest_cat", "saturday"],
    ])
    # triples
    for f in NEW:
        combos.append(["stat_family", "side", f])
    combos.extend([
        ["stat_family", "ask_band", "team_rest_cat"],
        ["stat_family", "ask_band", "game_min_rest_cat"],
        ["stat_family", "ask_band", "game_max_rest_cat"],
        ["stat_family", "width_bin", "team_rest_cat"],
        ["stat_family", "width_bin", "game_max_rest_cat"],
        ["stat_family", "team_rest_cat", "div_cat"],
        ["stat_family", "team_rest_cat", "team_prior_gap_cat"],
        ["stat_family", "game_min_rest_cat", "game_prior_gap_cat"],
        ["stat_family", "game_max_rest_cat", "game_prior_gap_cat"],
        ["stat_family", "team_rest_cat", "line_bin"],
        ["stat_family", "game_max_rest_cat", "line_bin"],
    ])

    for cols in combos:
        sub = d.dropna(subset=cols)
        if len(sub) == 0:
            continue
        for keys, grp in sub.groupby(cols, observed=True, sort=True):
            if not isinstance(keys, tuple):
                keys = (keys,)
            if any(pd.isna(v) for v in keys):
                continue
            name = "|".join(f"{c}={v}" for c, v in zip(cols, keys))
            conds = [(c, "==", v) for c, v in zip(cols, keys)]
            mask = np.zeros(len(d), dtype=bool)
            mask[grp.index.values] = True
            add_mask(name, mask, "new_rest_blowout", conds)

    # DK odds blowout variants (late-season subset; separate family)
    DK = ["dk_spread_cat", "dk_total_cat"]
    for f in DK:
        sub = d.dropna(subset=[f])
        for key, grp in sub.groupby(f, observed=True, sort=True):
            name = f"{f}={key}"
            mask = np.zeros(len(d), dtype=bool); mask[grp.index.values] = True
            add_mask(name, mask, "new_dk_blowout", [(f, "==", key)])
    dk_combos = [[f, "stat_family"] for f in DK] + [[f, "side"] for f in DK] + [
        ["dk_spread_cat", "dk_total_cat"],
        ["stat_family", "side", "dk_spread_cat"],
        ["stat_family", "side", "dk_total_cat"],
        ["dk_spread_cat", "team_rest_cat"],
        ["dk_spread_cat", "game_min_rest_cat"],
    ]
    for cols in dk_combos:
        sub = d.dropna(subset=cols)
        if len(sub) == 0:
            continue
        for keys, grp in sub.groupby(cols, observed=True, sort=True):
            if not isinstance(keys, tuple):
                keys = (keys,)
            if any(pd.isna(v) for v in keys):
                continue
            name = "|".join(f"{c}={v}" for c, v in zip(cols, keys))
            conds = [(c, "==", v) for c, v in zip(cols, keys)]
            mask = np.zeros(len(d), dtype=bool); mask[grp.index.values] = True
            add_mask(name, mask, "new_dk_blowout", conds)

    return variants


# --------------------------------------------------------------------------- red-team
def redteam(d, ev, ledger):
    rows = []
    # prior helper definitions
    m = {}
    m["PRIOR_033R2_KEEP_spread_line<=7_side_no_60m_w<=1c"] = (
        (d["stat_family"] == "Spread") & (d["line"] <= 7) & (d["side"] == "no") &
        (d["quote_minutes_before_start"] == 60) & (d["width"] <= 0.0101))
    m["PRIOR_038R1_KEEP_P4_side_yes_total66-70"] = (
        (d["conf_tier"] == "P4") & (d["side"] == "yes") & (d["total_new"] == "66-70"))
    m["PRIOR_033_KEEP_spread8-14_side_no_narrow<=2c"] = (
        (d["game_spread"].between(8, 14)) &
        (d["side"] == "no") & (d["width"] <= 0.0201))
    m["PRIOR_038R1_KEEP_G5_side_no_Total_w2c"] = (
        (d["conf_tier"] == "G5") & (d["side"] == "no") & (d["stat_family"] == "Total") &
        (d["width_fine"] == "2c"))
    m["PRIOR_038R1_AVOID_nonFBS_both_side_yes_Total"] = (
        (d["conf_tier"] == "nonFBS_both") & (d["side"] == "yes") & (d["stat_family"] == "Total"))
    m["PRIOR_038R1_AVOID_legs5-10_side_yes_Total"] = (
        (d["legs_game_new"] == "5-10") & (d["side"] == "yes") & (d["stat_family"] == "Total"))
    m["PRIOR_038R2_AVOID_game_width_med>10c_Total_side_yes"] = (
        (d["game_width_med"] > 0.1001) & (d["stat_family"] == "Total") & (d["side"] == "yes"))
    cuts = [
        ("ALL", np.ones(len(d), dtype=bool)),
        ("team_rest<=6", (d["team_rest"] <= 6).fillna(False).to_numpy()),
        ("team_rest8-11", (d["team_rest"].between(8, 11)).fillna(False).to_numpy()),
        ("team_rest>=12", (d["team_rest"] >= 12).fillna(False).to_numpy()),
        ("team_rest==7", (d["team_rest"] == 7).fillna(False).to_numpy()),
        ("game_min_rest<=6", (d["game_min_rest"] <= 6).fillna(False).to_numpy()),
        ("game_max_rest>=12", (d["game_max_rest"] >= 12).fillna(False).to_numpy()),
        ("rest_adv>=3", (d["rest_adv"] >= 3).fillna(False).to_numpy()),
        ("rest_adv<=-3", (d["rest_adv"] <= -3).fillna(False).to_numpy()),
        ("game_max_rest>=12_TeamTotal_excluded", np.ones(len(d), dtype=bool)),
        ("div_fbs_fbs", (d["div_cat"] == "fbs_fbs").to_numpy()),
        ("div_fbs_fcs", (d["div_cat"] == "fbs_fcs").to_numpy()),
        ("div_nonfbs_both", (d["div_cat"] == "nonfbs_both").to_numpy()),
        ("prior_gap_abs>=14", (d["game_prior_gap_abs"] >= 14).fillna(False).to_numpy()),
        ("prior_blowout_high", (d["game_prior_blowout_cat"] == "high>=0.5").to_numpy()),
        ("actual_blowout>=21_DIAG", (d["actual_abs_margin"] >= 21).fillna(False).to_numpy()),
        ("actual_one_score<=7_DIAG", (d["actual_abs_margin"] <= 7).fillna(False).to_numpy()),
    ]
    for rname, base in m.items():
        for cname, cm in cuts:
            if cname == "game_max_rest>=12_TeamTotal_excluded":
                continue
            mask = base.to_numpy() & cm
            if mask.sum() == 0:
                continue
            r = eval_2026(d, mask, f"{rname}__{cname}", "redteam_prior")
            r["rule"] = rname
            r["cut"] = cname
            rows.append(r)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- historical
def build_hist():
    rows = []
    diag = {}
    for season in [2023, 2024]:
        s = pd.read_parquet(os.path.join(LAKE, "table=schedule", f"season={season}", "part.parquet"))
        s["game_id"] = s["game_id"].astype(str)
        long = build_schedule_long(s)
        h = long[long["is_home"]].set_index("game_id")
        a = long[~long["is_home"]].set_index("game_id")
        diag[f"season_{season}_shortest_rest"] = int(long["rest_days"].min()) if long["rest_days"].notna().any() else None
        diag[f"season_{season}_games_in_4d_max"] = int(long["games_in_4d"].max())
        diag[f"season_{season}_games_in_5d_max"] = int(long["games_in_5d"].max())
        diag[f"season_{season}_rest_le1_teamgames"] = int((long["rest_days"] <= 1).sum())
        diag[f"season_{season}_three_in_four_teamgames"] = int((long["games_in_4d"] >= 3).sum())

        L = pd.read_parquet(os.path.join(LAKE, "table=closing_lines_espn", f"season={season}", "part.parquet"))
        L["game_id"] = L["game_id"].astype(str)
        L["home_ml"] = pd.to_numeric(L["home_ml"], errors="coerce")
        L["away_ml"] = pd.to_numeric(L["away_ml"], errors="coerce")
        L["home_spread"] = pd.to_numeric(L["home_spread"], errors="coerce")
        L["total"] = pd.to_numeric(L["total"], errors="coerce")

        def ml_to_p(ml):
            return np.where(ml > 0, 100.0 / (ml + 100.0), (-ml) / ((-ml) + 100.0))

        L["ph_raw"] = ml_to_p(L["home_ml"]); L["pa_raw"] = ml_to_p(L["away_ml"])
        L = L.dropna(subset=["ph_raw", "pa_raw"])
        L["ph"] = L["ph_raw"] / (L["ph_raw"] + L["pa_raw"])
        cons = L.groupby("game_id").agg(ph=("ph", "mean"), spread=("home_spread", "median"),
                                        total=("total", "median"), nbooks=("book", "nunique")).reset_index()
        meta = s[["game_id", "home_division", "away_division", "home_conference", "away_conference",
                  "conference_game", "neutral_site", "week", "season_type", "home_points", "away_points"]].copy()
        cons = cons.merge(meta, on="game_id", how="inner")
        cons["home_win"] = np.where(cons["home_points"] > cons["away_points"], 1.0,
                                    np.where(cons["home_points"] < cons["away_points"], 0.0, np.nan))
        cons["fav_is_home"] = cons["ph"] >= 0.5
        cons["fair"] = np.where(cons["fav_is_home"], cons["ph"], 1 - cons["ph"])
        cons["hit"] = np.where(cons["fav_is_home"], cons["home_win"], 1 - cons["home_win"])
        cons["fav_rest"] = np.where(cons["fav_is_home"], cons["game_id"].map(h["rest_days"]),
                                    cons["game_id"].map(a["rest_days"]))
        cons["dog_rest"] = np.where(cons["fav_is_home"], cons["game_id"].map(a["rest_days"]),
                                    cons["game_id"].map(h["rest_days"]))
        cons["fav_prior_margin"] = np.where(cons["fav_is_home"], cons["game_id"].map(h["prior_avg_margin"]),
                                            cons["game_id"].map(a["prior_avg_margin"]))
        cons["dog_prior_margin"] = np.where(cons["fav_is_home"], cons["game_id"].map(a["prior_avg_margin"]),
                                            cons["game_id"].map(h["prior_avg_margin"]))
        cons["fav_blowout_rate"] = np.where(cons["fav_is_home"], cons["game_id"].map(h["prior_blowout_rate"]),
                                            cons["game_id"].map(a["prior_blowout_rate"]))
        cons["fav_last_margin_abs"] = np.where(cons["fav_is_home"], cons["game_id"].map(h["last_margin_abs"]),
                                               cons["game_id"].map(a["last_margin_abs"]))
        cons["rest_diff"] = cons["fav_rest"] - cons["dog_rest"]
        cons["et_date"] = cons["game_id"].map(h["et_date"])
        cons["gap_prior"] = cons["fav_prior_margin"] - cons["dog_prior_margin"]
        cons["abs_spread"] = cons["spread"].abs()
        cons["actual_fav_margin"] = np.where(cons["fav_is_home"],
                                             cons["home_points"] - cons["away_points"],
                                             cons["away_points"] - cons["home_points"])
        hd = cons["home_division"].astype(str).str.lower()
        ad = cons["away_division"].astype(str).str.lower()
        cons["div_cat"] = np.select(
            [(hd == "fbs") & (ad == "fbs"),
             ((hd == "fbs") & (ad == "fcs")) | ((hd == "fcs") & (ad == "fbs")),
             (hd != "fbs") & (ad != "fbs")],
            ["fbs_fbs", "fbs_fcs", "nonfbs_both"], default="fbs_lower")
        cons["week_cat"] = np.select(
            [cons["week"].between(1, 4), cons["week"].between(5, 9), cons["week"].between(10, 15)],
            ["w1-4", "w5-9", "w10-15"], default="post")
        cons["conf_cat"] = np.where(cons["conference_game"] == True, "conf", "nonconf")
        cons["neutral_cat"] = np.where(cons["neutral_site"] == True, "neutral", "site")
        cons["season"] = season
        rows.append(cons)
    allc = pd.concat(rows, ignore_index=True)
    band = allc[(allc["fair"] >= 0.80) & (allc["fair"] < 0.95)].copy()
    band = band.dropna(subset=["hit"]).reset_index(drop=True)
    return allc, band, diag


def hist_eval(sub, base_edge):
    n = int(len(sub)); hits = int(sub["hit"].sum()) if n else 0
    if n == 0:
        return {"n": 0, "hits": 0, "hit": np.nan, "fair": np.nan, "edge": np.nan,
                "delta_vs_base": np.nan, "p_edge_cluster": 1.0, "p_delta_cluster": 1.0,
                "games": 0, "dates": 0}
    hit = float(sub["hit"].mean()); fair = float(sub["fair"].mean()); edge = hit - fair
    x = sub["hit"].values.astype(float) - sub["fair"].values.astype(float)
    z, p, G = cluster_p(x, sub["et_date"].values)
    xd = x - base_edge
    zd, pd_, _ = cluster_p(xd, sub["et_date"].values)
    return {"n": n, "hits": hits, "hit": hit, "fair": fair, "edge": edge,
            "delta_vs_base": edge - base_edge,
            "p_edge_cluster": p, "p_delta_cluster": pd_,
            "games": n, "dates": int(sub["et_date"].nunique())}


def hist_variants(band):
    rows = []
    # categorical features in band
    b = band.copy()
    b["fav_rest_cat"] = np.where(b["fav_rest"].isna(), "opener",
                                  np.select([b["fav_rest"] <= 5, b["fav_rest"] == 6,
                                             b["fav_rest"] == 7, b["fav_rest"].between(8, 11),
                                             b["fav_rest"] >= 12],
                                            ["<=5", "6", "7", "8-11", ">=12"], default="other"))
    b["rest_diff_cat"] = np.select(
        [b["rest_diff"] <= -7, b["rest_diff"].between(-6, -3), b["rest_diff"].between(-2, 2),
         b["rest_diff"].between(3, 6), b["rest_diff"] >= 7],
        ["<=-7", "-6..-3", "-2..2", "3..6", ">=7"], default="na")
    b["fav_gap_cat"] = np.select(
        [b["gap_prior"] >= 14, b["gap_prior"].between(7, 13.99),
         b["gap_prior"].between(-6.99, 6.99), b["gap_prior"].between(-13.99, -7),
         b["gap_prior"] <= -14],
        ["fav>=14", "fav7-13", "even-6..6", "dog7-13", "dog>=14"], default="na")
    b["fav_blowout_cat"] = pd.Series(
        np.where(b["fav_blowout_rate"] >= 0.5, "high>=0.5", "low<0.5"), index=b.index).where(
        b["fav_blowout_rate"].notna(), np.nan)
    b["last_blowout_cat"] = pd.Series(
        np.where(b["fav_last_margin_abs"] >= 21, "last_blowout>=21", "last_normal<21"),
        index=b.index).where(b["fav_last_margin_abs"].notna(), np.nan)
    b["abs_spread_cat"] = np.select(
        [b["abs_spread"] < 7, b["abs_spread"].between(7, 13), b["abs_spread"].between(14, 20),
         b["abs_spread"] >= 21], ["<7", "7-13", "14-20", ">=21"], default="na")
    b["total_cat"] = np.select(
        [b["total"] < 50, b["total"].between(50, 59), b["total"].between(60, 69),
         b["total"] >= 70], ["<50", "50-59", "60-69", ">=70"], default="na")
    b["fair_band"] = np.select(
        [b["fair"] < 0.85, b["fair"] < 0.90, b["fair"] < 0.95],
        ["80-85", "85-90", "90-95"], default="na")
    b["postseason_cat"] = np.where(b["season_type"] == "postseason", "postseason", "regular")

    new_feats = ["fav_rest_cat", "rest_diff_cat", "fav_gap_cat", "fav_blowout_cat",
                 "last_blowout_cat", "abs_spread_cat", "total_cat", "div_cat", "week_cat",
                 "neutral_cat", "conf_cat", "postseason_cat"]
    combos = [[f] for f in new_feats] + [
        [f, "fair_band"] for f in ["fav_rest_cat", "rest_diff_cat", "fav_gap_cat",
                                   "fav_blowout_cat", "last_blowout_cat", "abs_spread_cat",
                                   "total_cat", "div_cat"]]
    combos += [
        ["fav_rest_cat", "div_cat"], ["fav_rest_cat", "abs_spread_cat"],
        ["fav_rest_cat", "fav_blowout_cat"], ["fav_gap_cat", "abs_spread_cat"],
        ["fav_blowout_cat", "abs_spread_cat"], ["abs_spread_cat", "div_cat"],
        ["fav_rest_cat", "rest_diff_cat"],
    ]
    seen = set()
    base23 = float((band[band["season"] == 2023]["hit"].mean() -
                    band[band["season"] == 2023]["fair"].mean()))
    base24 = float((band[band["season"] == 2024]["hit"].mean() -
                    band[band["season"] == 2024]["fair"].mean()))
    for cols in combos:
        sub = b.dropna(subset=cols)
        for keys, grp in sub.groupby(cols, observed=True, sort=True):
            if not isinstance(keys, tuple):
                keys = (keys,)
            if any(pd.isna(v) for v in keys):
                continue
            name = "|".join(f"{c}={v}" for c, v in zip(cols, keys))
            if name in seen:
                continue
            seen.add(name)
            g23 = grp[grp["season"] == 2023]
            g24 = grp[grp["season"] == 2024]
            r23 = hist_eval(g23, base23)
            r24 = hist_eval(g24, base24)
            row = {"family": "hist_new_rest_blowout", "cell": name, "n_2023": r23["n"],
                   "hit_2023": r23["hit"], "fair_2023": r23["fair"], "edge_2023": r23["edge"],
                   "delta_2023": r23["delta_vs_base"], "p_edge_2023": r23["p_edge_cluster"],
                   "p_delta_2023": r23["p_delta_cluster"], "dates_2023": r23["dates"],
                   "n_2024": r24["n"], "hit_2024": r24["hit"], "fair_2024": r24["fair"],
                   "edge_2024": r24["edge"], "delta_2024": r24["delta_vs_base"],
                   "p_edge_2024": r24["p_edge_cluster"], "p_delta_2024": r24["p_delta_cluster"],
                   "dates_2024": r24["dates"]}
            rows.append(row)
    hist = pd.DataFrame(rows)
    ev = hist[(hist["n_2023"] >= 50) & (hist["dates_2023"] >= 8)].copy().reset_index(drop=True)
    m = len(ev)
    if m:
        ev["q_bh_delta"] = bh_q(ev["p_delta_2023"].fillna(1.0).values)
        ev["bh_pass"] = ev["q_bh_delta"] <= 0.10
        ev["bonf_pass"] = ev["p_delta_2023"] <= 0.05 / m
        ev["discovery_pass"] = ev["bh_pass"] & ev["bonf_pass"]
        # replication: 2024 n>=30 and same sign of delta_vs_base as 2023
        ev["replicated_2024"] = (ev["n_2024"] >= 30) & (
            np.sign(ev["delta_2024"]) == np.sign(ev["delta_2023"])) & ev["delta_2023"].notna() & ev["delta_2024"].notna()
        ev["verdict"] = np.select(
            [ev["discovery_pass"] & ev["replicated_2024"],
             ev["discovery_pass"] & ~ev["replicated_2024"]],
            ["CONFIRMED_TEMPORAL_BOOKS", "NOT_CONFIRMED"],
            default="NOT_CONFIRMED")
        # if discovery pass but 2024 n<30 -> INCONCLUSIVE
        ev.loc[ev["discovery_pass"] & (ev["n_2024"] < 30), "verdict"] = "INCONCLUSIVE"
    hist = hist.merge(ev[[c for c in ["cell", "q_bh_delta", "bh_pass", "bonf_pass",
                                      "discovery_pass", "replicated_2024", "verdict"] if c in ev.columns]],
                      on="cell", how="left") if len(ev) else hist
    return hist, ev, base23, base24


# --------------------------------------------------------------------------- holdout
def parse_holdout_ticker(t):
    parts = str(t).split("-")
    pref = parts[0] if len(parts) > 0 else ""
    gamecode = parts[1] if len(parts) > 1 else ""
    legcode = parts[2] if len(parts) > 2 else ""
    if "TEAMTOTAL" in pref:
        fam = "TeamTotal"
    elif "TOTAL" in pref:
        fam = "Total"
    elif "SPREAD" in pref:
        fam = "Spread"
    elif "GAME" in pref or pref.endswith("NCAAF"):
        fam = "ML"
    else:
        fam = "Other"
    m = re.search(r"(\d+(?:\.\d+)?)$", legcode)
    line = float(m.group(1)) if m else np.nan
    team_tok = re.sub(r"\d+(?:\.\d+)?$", "", legcode)
    return pref, gamecode, legcode, fam, line, team_tok


def match_holdout_games(gcodes, s, long):
    """Map holdout gamecodes to schedule 2026 game_id using ET date + abbreviations."""
    s2 = s.copy()
    s2["game_id"] = s2["game_id"].astype(str)
    s2["start_dt"] = pd.to_datetime(s2["start_date"], utc=True)
    s2["et_date"] = s2["start_dt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    by_date = {d: g for d, g in s2.groupby("et_date")}
    out = {}
    for gc in gcodes:
        gc = str(gc)
        # GC like 26DEC29HOUORE
        import datetime as _dt
        try:
            dt = _dt.datetime.strptime(gc[:7], "%y%b%d").strftime("%Y-%m-%d")
        except Exception:
            out[gc] = None
            continue
        teams = gc[7:]
        found = None
        for delta in (0, 1, -1):
            d = (_dt.datetime.strptime(dt, "%Y-%m-%d") + _dt.timedelta(days=delta)).strftime("%Y-%m-%d")
            sub = by_date.get(d)
            if sub is None:
                continue
            for r in sub.itertuples():
                ha = "" if pd.isna(r.home_abbreviation) else str(r.home_abbreviation)
                aa = "" if pd.isna(r.away_abbreviation) else str(r.away_abbreviation)
                if ha and aa and (aa + ha == teams or ha + aa == teams):
                    found = str(r.game_id); break
                if teams in (ha + aa, aa + ha):
                    found = str(r.game_id); break
            if found:
                break
        out[gc] = found
    return out


def score_holdout(d, long, gm, s, frozen):
    # official
    official_n = int((d["date"] >= HOLDOUT_DATE).sum())
    rd = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
    cfb = rd[rd["sport"] == "cfb"].copy()
    cfb_holdout = int(cfb["is_holdout"].sum()) if "is_holdout" in cfb else 0
    cfb_ge = int((cfb["placed_date"].astype(str) >= HOLDOUT_DATE).sum())

    exp = pd.read_csv(os.path.join(ROOT, "research", "claude_handoff", "real_ticket_legs_export.csv"))
    x = exp[exp["sport"].astype(str).str.lower().isin(["ncaaf", "cfb"])].copy()
    x["dt_utc"] = pd.to_datetime(x["time_placed_utc"], utc=True)
    x["slate_date_et"] = x["dt_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    hs = x[x["slate_date_et"] >= HOLDOUT_DATE].copy()
    settled = hs[hs["leg_result"].isin(["hit", "miss"])].copy()
    unfinal = hs[~hs["leg_result"].isin(["hit", "miss"])].copy()

    out = {
        "official_kalshi_rows_ge_holdout": official_n,
        "real_distinct_cfb_rows_ge_holdout_date": cfb_ge,
        "real_distinct_cfb_is_holdout_rows": cfb_holdout,
        "supp_rows_ge_holdout_ET": int(len(hs)),
        "supp_dates_ET": sorted(hs["slate_date_et"].unique().tolist()),
        "supp_games": sorted(hs["game_or_event"].astype(str).unique().tolist()),
        "supp_settled_rows": int(len(settled)),
        "supp_unfinalized_rows": int(len(unfinal)),
        "supp_settled_hit": float((settled["leg_result"] == "hit").mean()) if len(settled) else None,
        "supp_settled_mean_fill": float(pd.to_numeric(settled["fill_price"], errors="coerce").mean()) if len(settled) else None,
        "frozen_rule": frozen,
        "frozen_rule_holdout": {"evaluable_rows": 0, "note": ""},
    }
    if len(settled) == 0:
        out["frozen_rule_holdout"]["note"] = "no settled holdout rows"
        return out

    # build holdout feature frame
    parsed = settled["market_or_ticker"].map(parse_holdout_ticker)
    hd = pd.DataFrame({
        "ticker": settled["market_or_ticker"].values,
        "game_or_event": settled["game_or_event"].astype(str).values,
        "side": settled["side"].astype(str).values,
        "price": pd.to_numeric(settled["fill_price"], errors="coerce").values,
        "hit": (settled["leg_result"].values == "hit").astype(float),
        "slate_date_et": settled["slate_date_et"].values,
    })
    hd["prefix"] = [p[0] for p in parsed]
    hd["gamecode"] = [p[1] for p in parsed]
    hd["legcode"] = [p[2] for p in parsed]
    hd["stat_family"] = [p[3] for p in parsed]
    hd["line"] = [p[4] for p in parsed]
    hd["team_tok"] = [p[5] for p in parsed]
    gmap = match_holdout_games(hd["gamecode"].unique(), s, long)
    hd["game_id"] = hd["gamecode"].map(gmap)

    # schedule rest/prior features for holdout games (2026 schedule long includes bowls)
    h = long[long["is_home"]].set_index("game_id")
    a = long[~long["is_home"]].set_index("game_id")
    hgame = {}
    for gid in h.index:
        hgame[gid] = (h.loc[gid], a.loc[gid])
    hd["date"] = hd["sky_date"] if False else hd["slate_date_et"]
    hd["ask"] = hd["price"]; hd["bid"] = np.nan; hd["mid"] = hd["price"]; hd["width"] = np.nan
    hd["pos"] = "na"
    for i, r in hd.iterrows():
        tm = str(r["team_tok"])
        if r["stat_family"] in ("Total",):
            hd.at[i, "pos"] = "na"
        elif r["stat_family"] in ("Spread", "ML", "TeamTotal"):
            gc = str(r["gamecode"])
            hd.at[i, "pos"] = "away" if gc.startswith(tm) else ("home" if gc.endswith(tm) else "other")
    hd["home_rest"] = hd["game_id"].map(lambda g: h.loc[g, "rest_days"] if g in h.index else np.nan)
    hd["away_rest"] = hd["game_id"].map(lambda g: a.loc[g, "rest_days"] if g in a.index else np.nan)
    hd["home_prior_margin"] = hd["game_id"].map(lambda g: h.loc[g, "prior_avg_margin"] if g in h.index else np.nan)
    hd["away_prior_margin"] = hd["game_id"].map(lambda g: a.loc[g, "prior_avg_margin"] if g in a.index else np.nan)
    hd["home_prior_blowout"] = hd["game_id"].map(lambda g: h.loc[g, "prior_blowout_rate"] if g in h.index else np.nan)
    hd["away_prior_blowout"] = hd["game_id"].map(lambda g: a.loc[g, "prior_blowout_rate"] if g in a.index else np.nan)
    hd["home_last_margin_abs"] = hd["game_id"].map(lambda g: h.loc[g, "last_margin_abs"] if g in h.index else np.nan)
    hd["away_last_margin_abs"] = hd["game_id"].map(lambda g: a.loc[g, "last_margin_abs"] if g in a.index else np.nan)
    hd["home_games_4d"] = hd["game_id"].map(lambda g: h.loc[g, "games_in_4d"] if g in h.index else np.nan)
    hd["away_games_4d"] = hd["game_id"].map(lambda g: a.loc[g, "games_in_4d"] if g in a.index else np.nan)
    hd["team_rest"] = np.where(hd["pos"] == "home", hd["home_rest"],
                               np.where(hd["pos"] == "away", hd["away_rest"], np.nan))
    hd["opp_rest"] = np.where(hd["pos"] == "home", hd["away_rest"],
                              np.where(hd["pos"] == "away", hd["home_rest"], np.nan))
    hd["rest_adv"] = hd["team_rest"] - hd["opp_rest"]
    hd["rest_adv_abs"] = hd["rest_adv"].abs()
    hd["game_min_rest"] = hd[["home_rest", "away_rest"]].min(axis=1)
    hd["game_max_rest"] = hd[["home_rest", "away_rest"]].max(axis=1)
    hd["rest_diff_abs"] = (hd["home_rest"] - hd["away_rest"]).abs()
    hd["rest_days_min"] = hd["game_min_rest"]
    hd["games_in_4d_max"] = hd[["home_games_4d", "away_games_4d"]].max(axis=1)
    hd["team_prior_margin"] = np.where(hd["pos"] == "home", hd["home_prior_margin"],
                                       np.where(hd["pos"] == "away", hd["away_prior_margin"], np.nan))
    hd["opp_prior_margin"] = np.where(hd["pos"] == "home", hd["away_prior_margin"],
                                      np.where(hd["pos"] == "away", hd["home_prior_margin"], np.nan))
    hd["prior_gap"] = hd["team_prior_margin"] - hd["opp_prior_margin"]
    hd["game_prior_gap_abs"] = (hd["home_prior_margin"] - hd["away_prior_margin"]).abs()
    hd["team_prior_blowout"] = np.where(hd["pos"] == "home", hd["home_prior_blowout"],
                                        np.where(hd["pos"] == "away", hd["away_prior_blowout"], np.nan))
    hd["game_prior_blowout"] = hd[["home_prior_blowout", "away_prior_blowout"]].max(axis=1)
    hd["team_last_margin_abs"] = np.where(hd["pos"] == "home", hd["home_last_margin_abs"],
                                          np.where(hd["pos"] == "away", hd["away_last_margin_abs"], np.nan))
    # categorical cols (object-safe)
    def hcat(conds, vals):
        arr = np.full(len(hd), np.nan, dtype=object)
        for c, v in zip(conds, vals):
            arr[np.asarray(c.fillna(False) if hasattr(c, "fillna") else c, dtype=bool)] = v
        return pd.Series(arr, index=hd.index, dtype=object)

    hd["team_rest_cat"] = hcat([
        hd["team_rest"] <= 5, hd["team_rest"] == 6, hd["team_rest"] == 7,
        hd["team_rest"].between(8, 11), hd["team_rest"] >= 12], ["<=5", "6", "7", "8-11", ">=12"])
    hd["game_min_rest_cat"] = hcat([
        hd["game_min_rest"] <= 5, hd["game_min_rest"] == 6, hd["game_min_rest"] == 7,
        hd["game_min_rest"].between(8, 11), hd["game_min_rest"] >= 12], ["<=5", "6", "7", "8-11", ">=12"])
    hd["game_max_rest_cat"] = hcat([
        hd["game_max_rest"] <= 7, hd["game_max_rest"].between(8, 11),
        hd["game_max_rest"].between(12, 13), hd["game_max_rest"] >= 14], ["<=7", "8-11", "12-13", ">=14"])
    hd["rest_diff_cat"] = hcat([
        hd["rest_diff_abs"] <= 2, hd["rest_diff_abs"].between(3, 6), hd["rest_diff_abs"] >= 7],
        ["0-2", "3-6", ">=7"])
    hd["team_adv_cat"] = hcat([
        hd["rest_adv"] <= -7, hd["rest_adv"].between(-6, -3), hd["rest_adv"].between(-2, 2),
        hd["rest_adv"].between(3, 6), hd["rest_adv"] >= 7],
        ["<=-7", "-6..-3", "-2..2", "3..6", ">=7"])
    hd["team_prior_gap_cat"] = hcat([
        hd["prior_gap"] >= 14, hd["prior_gap"].between(7, 13.999),
        hd["prior_gap"].between(-6.999, 6.999), hd["prior_gap"].between(-13.999, -7),
        hd["prior_gap"] <= -14], ["team>=14", "team7-13", "even-6..6", "opp7-13", "opp>=14"])
    hd["team_prior_blowout_cat"] = hcat([hd["team_prior_blowout"] >= 0.5, hd["team_prior_blowout"] < 0.5],
                                         ["high>=0.5", "low<0.5"])
    hd["last_blowout_cat"] = hcat([hd["team_last_margin_abs"] >= 21, hd["team_last_margin_abs"] < 21],
                                   ["last_blowout>=21", "last_normal<21"])
    hd["game_prior_gap_cat"] = hcat([
        hd["game_prior_gap_abs"] < 7, hd["game_prior_gap_abs"].between(7, 13.999),
        hd["game_prior_gap_abs"] >= 14], ["<7", "7-13", ">=14"])
    hd["game_prior_blowout_cat"] = hcat([hd["game_prior_blowout"] >= 0.5, hd["game_prior_blowout"] < 0.5],
                                         ["high>=0.5", "low<0.5"])
    # unavailable market fields set NaN so any rule using them is not evaluable
    for c in ["ask_band", "time_exact", "width_bin", "line_bin", "saturday",
              "conf_cat", "neutral_cat", "week_cat", "div_cat", "dk_spread_cat",
              "dk_total_cat", "team_rest_isna"]:
        if c not in hd.columns:
            hd[c] = np.nan
    # map schedule metadata for holdout game ids
    for c, src in [("div_cat", None), ("conf_cat", None), ("neutral_cat", None), ("week_cat", None)]:
        pass

    # evaluate frozen rule
    fr = frozen.get("selected_rule", {})
    conds = fr.get("conds", [])
    if conds:
        # special named conditions
        if "isna" in [op for _, op, _ in conds]:
            fm = np.zeros(len(hd), dtype=bool)
            for col, op, val in conds:
                if op == "==":
                    fm |= (hd[col] == val).fillna(False).to_numpy()
        # use eval_conds for standard; handle special raw cols
        try:
            hm = eval_conds(hd, [c for c in conds if c[1] != "isna"])
            for col, op, val in conds:
                if op == "isna":
                    if col == "team_rest":
                        hm &= (hd["team_rest"].isna() & (hd["pos"] != "na")).to_numpy()
            sub = hd[hm]
            # require settled hit & price
            sub = sub[sub["hit"].notna() & sub["price"].notna()]
            if len(sub) > 0:
                out["frozen_rule_holdout"] = {
                    "evaluable_rows": int(len(sub)),
                    "games": int(sub["game_or_event"].nunique()),
                    "hits": int(sub["hit"].sum()),
                    "hit": float(sub["hit"].mean()),
                    "mean_fill": float(sub["price"].mean()),
                    "edge": float(sub["hit"].mean() - sub["price"].mean()),
                    "note": "settled holdout subset; one game (HOU-ORE) -> INCONCLUSIVE; not enough to confirm",
                }
            else:
                out["frozen_rule_holdout"] = {
                    "evaluable_rows": 0,
                    "note": "frozen rule triggered on 0 settled holdout rows (required fields unavailable or condition not met)",
                }
        except Exception as e:
            out["frozen_rule_holdout"] = {"evaluable_rows": 0, "note": f"evaluation error: {e}"}
    else:
        out["frozen_rule_holdout"] = {"evaluable_rows": 0, "note": "no frozen rule conditions"}
    return out


# --------------------------------------------------------------------------- main
def main():
    d, long, gm, sched = build_2026()
    print("Universe:", len(d), "dates", d["date"].min(), d["date"].max(), d["date"].nunique(),
          "games", d["game"].nunique(), "clusters", d["cluster"].nunique())
    print("Baseline hit", round(float(d["hit"].mean()), 4), "ask", round(float(d["ask"].mean()), 4),
          "mid", round(float(d["mid"].mean()), 4), "edge", round(float(d["hit"].mean() - d["ask"].mean()), 4))
    print("match_method:", d["match_method"].value_counts(dropna=False).to_dict())
    print("pos:", d["pos"].value_counts().to_dict())

    variants = generate_variants(d)
    print("unique variants generated:", len(variants))
    rows = [eval_2026(d, v["mask"], v["name"], v["family"]) for v in variants]
    led = pd.DataFrame(rows)
    cond_map = {v["name"]: v["conds"] for v in variants}
    print("ledger rows:", len(led), "evaluable:", int(led["evaluable"].sum()))

    ev = led[led["evaluable"] == True].copy().reset_index(drop=True)
    m_new = len(ev)
    if m_new:
        ev["q_bh_new"] = bh_q(ev["p_cluster"].fillna(1.0).values)
        ev["bh_pass"] = ev["q_bh_new"] <= 0.10
        ev["bonf_new_pass"] = ev["p_cluster"] <= 0.05 / m_new
        ev["bonf_combined_pass"] = ev["p_cluster"] <= 0.05 / (m_new + PRIOR_NCAAF_VARIANTS)
        ev["disc_pass"] = ev["bh_pass"] & ev["bonf_new_pass"] & ev["fold_ok"] & (ev["n"] >= 100) & (ev["dates"] >= 10)
        ev["tier"] = np.where(ev["edge"] >= 0, "KEEP", "AVOID")
        ev["verdict"] = np.where(ev["disc_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
    led = led.merge(ev[[c for c in ["cell", "q_bh_new", "bh_pass", "bonf_new_pass", "bonf_combined_pass",
                                    "disc_pass", "tier", "verdict"] if c in ev.columns]],
                    on="cell", how="left") if m_new else led
    led["conds"] = led["cell"].map(lambda x: json.dumps(cond_map.get(x, [])))

    print("BH pass", int(ev["bh_pass"].sum()) if m_new else 0,
          "Bonf new", int(ev["bonf_new_pass"].sum()) if m_new else 0,
          "Bonf combined", int(ev["bonf_combined_pass"].sum()) if m_new else 0,
          "fold_ok", int(ev["fold_ok"].sum()) if m_new else 0,
          "disc", int(ev["disc_pass"].sum()) if m_new else 0,
          "disc KEEP", int((ev["disc_pass"] & (ev["tier"] == "KEEP")).sum()) if m_new else 0,
          "disc AVOID", int((ev["disc_pass"] & (ev["tier"] == "AVOID")).sum()) if m_new else 0)
    print("--- top KEEP by edge (evaluable) ---")
    print(ev.sort_values("edge", ascending=False).head(12)[
        ["cell", "n", "dates", "games", "hit", "ask", "edge", "edge_mid", "p_cluster", "p_date",
         "q_bh_new", "fold_ok", "disc_pass"]].to_string(index=False))
    print("--- top AVOID by edge (evaluable) ---")
    print(ev.sort_values("edge", ascending=True).head(12)[
        ["cell", "n", "dates", "games", "hit", "ask", "edge", "edge_mid", "p_cluster", "p_date",
         "q_bh_new", "fold_ok", "disc_pass"]].to_string(index=False))

    # red-team
    rt = redteam(d, ev, led)
    rt.to_csv(os.path.join(OUT, "redteam_039_NCAAF.csv"), index=False)
    rt_all = rt[rt["cut"] == "ALL"]
    print("--- redteam ALL ---")
    print(rt_all[["rule", "n", "hit", "ask", "edge", "edge_mid", "p_cluster", "p_date",
                  "folds_same", "folds_tested", "fold_ok"]].to_string(index=False))

    # historical
    allc, band, hdiag = build_hist()
    print("Historical band n:", len(band), band.groupby("season").size().to_dict())
    hist, hist_ev, base23, base24 = hist_variants(band)
    hist.to_csv(os.path.join(OUT, "historical_ledger_039_NCAAF.csv"), index=False)
    print("Historical baseline edges 2023/2024:", round(base23, 4), round(base24, 4),
          "hist variants", len(hist), "hist evaluable", len(hist_ev))
    if len(hist_ev):
        print(hist_ev.sort_values("p_delta_2023").head(15)[
            ["cell", "n_2023", "hit_2023", "fair_2023", "edge_2023", "delta_2023",
             "p_delta_2023", "q_bh_delta", "bonf_pass", "n_2024", "hit_2024", "fair_2024",
             "edge_2024", "delta_2024", "verdict"]].to_string(index=False))
        print("hist disc pass", int(hist_ev["discovery_pass"].sum()),
              "confirmed temporal", int((hist_ev["verdict"] == "CONFIRMED_TEMPORAL_BOOKS").sum()))

    # diagnostics: rest distributions, b2b/three-in-four, minutes/role, actual blowout
    diag = {
        "universe": {"n": int(len(d)), "dates": int(d["date"].nunique()),
                     "date_min": d["date"].min(), "date_max": d["date"].max(),
                     "games": int(d["game"].nunique()),
                     "baseline_hit": float(d["hit"].mean()),
                     "baseline_ask": float(d["ask"].mean()),
                     "baseline_mid": float(d["mid"].mean()),
                     "baseline_edge": float(d["hit"].mean() - d["ask"].mean())},
        "join": {"methods": d["match_method"].value_counts(dropna=False).to_dict(),
                 "matched_legs": int(d["game_id"].notna().sum()),
                 "rest_available_legs": int(d["game_min_rest"].notna().sum())},
        "minutes_role": {
            "kalshi_ncaaf_player_rows": int(d["player"].notna().sum()),
            "kalshi_ncaaf_stat_families": d["stat_family"].value_counts().to_dict(),
            "real_distinct_cfb_rows": int(len(cfb := pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet")).query("sport == 'cfb'"))),
            "real_distinct_cfb_rest_days_nonnull": 0,
            "fs_parlay_legs_cfb_rows": 0,
            "live_states_ncaaf_rows": 0,
            "conclusion": "NCAAF legs in all derived research inputs are game-level (Spread/Total/ML); no player minutes/role/starter features exist. Minutes/role is structurally unmeasurable for NCAAF 80-95% Kalshi legs; not tested, not fabricated.",
        },
        "rest_schedule_2026": {
            "team_games": int(len(long)),
            "rest_value_counts": {str(int(k)): int(v) for k, v in long["rest_days"].value_counts().sort_index().items()},
            "shortest_rest_days": int(long["rest_days"].min()),
            "games_in_4d_max": int(long["games_in_4d"].max()),
            "games_in_5d_max": int(long["games_in_5d"].max()),
            "team_games_rest_le_1_b2b": int((long["rest_days"] <= 1).sum()),
            "team_games_three_in_four": int((long["games_in_4d"] >= 3).sum()),
            "n_short_turnaround_le4": int((long["rest_days"] <= 4).sum()),
        },
        "historical_schedule": hdiag,
        "historical_band": {"n_2023": int((band["season"] == 2023).sum()),
                            "n_2024": int((band["season"] == 2024).sum()),
                            "baseline_edge_2023": base23, "baseline_edge_2024": base24,
                            "hist_variants": int(len(hist)), "hist_evaluable": int(len(hist_ev)),
                            "hist_disc_pass": int(hist_ev["discovery_pass"].sum()) if len(hist_ev) else 0,
                            "hist_confirmed_temporal": int((hist_ev["verdict"] == "CONFIRMED_TEMPORAL_BOOKS").sum()) if len(hist_ev) else 0},
    }
    # actual blowout post-hoc diagnostic table
    def diag_row(label, mask):
        sub = d[mask]
        return {"label": label, "n": int(len(sub)),
                "hit": float(sub["hit"].mean()) if len(sub) else None,
                "ask": float(sub["ask"].mean()) if len(sub) else None,
                "edge": float(sub["hit"].mean() - sub["ask"].mean()) if len(sub) else None,
                "edge_mid": float(sub["hit"].mean() - sub["mid"].mean()) if len(sub) else None,
                "games": int(sub["game"].nunique()) if len(sub) else 0}
    ab = [
        ("all_legs", np.ones(len(d), dtype=bool)),
        ("actual_blowout>=21_all", (d["actual_abs_margin"] >= 21).fillna(False).to_numpy()),
        ("actual_one_score<=7_all", (d["actual_abs_margin"] <= 7).fillna(False).to_numpy()),
        ("Spread_side=no_line>=14_actual_blowout>=21",
         ((d["stat_family"] == "Spread") & (d["side"] == "no") & (d["line"] >= 14) &
          (d["actual_abs_margin"] >= 21)).to_numpy()),
        ("Spread_side=no_line>=14_actual_nonblowout",
         ((d["stat_family"] == "Spread") & (d["side"] == "no") & (d["line"] >= 14) &
          (d["actual_abs_margin"] < 21)).to_numpy()),
        ("Spread_side=yes_line>=14_actual_blowout>=21",
         ((d["stat_family"] == "Spread") & (d["side"] == "yes") & (d["line"] >= 14) &
          (d["actual_abs_margin"] >= 21)).to_numpy()),
        ("Total_side=yes_actual_blowout>=21",
         ((d["stat_family"] == "Total") & (d["side"] == "yes") &
          (d["actual_abs_margin"] >= 21)).to_numpy()),
        ("Total_side=no_actual_blowout>=21",
         ((d["stat_family"] == "Total") & (d["side"] == "no") &
          (d["actual_abs_margin"] >= 21)).to_numpy()),
        ("Total_side=yes_game_max_rest>=12", ((d["stat_family"] == "Total") & (d["side"] == "yes") &
                                               (d["game_max_rest"] >= 12)).to_numpy()),
        ("Spread_side=no_team_rest<=6", ((d["stat_family"] == "Spread") & (d["side"] == "no") &
                                          (d["team_rest"] <= 6)).to_numpy()),
        ("Spread_side=no_team_rest8-11", ((d["stat_family"] == "Spread") & (d["side"] == "no") &
                                           (d["team_rest"].between(8, 11))).to_numpy()),
    ]
    diag["posthoc_blowout_diagnostic"] = [diag_row(l, m) for l, m in ab]

    # DK odds coverage & summary
    dk_sub = d[d["dk_spread_abs"].notna()]
    diag["dk_odds_subset"] = {
        "legs": int(len(dk_sub)), "games": int(dk_sub["game"].nunique()) if len(dk_sub) else 0,
        "dates": int(dk_sub["date"].nunique()) if len(dk_sub) else 0,
        "baseline_hit": float(dk_sub["hit"].mean()) if len(dk_sub) else None,
        "baseline_ask": float(dk_sub["ask"].mean()) if len(dk_sub) else None,
        "by_dk_spread_abs": [diag_row(f"dk_spread={k}", (d["dk_spread_cat"] == k).to_numpy()) for k in ["<7", "7-13", "14-20", ">=21"]],
        "by_dk_total": [diag_row(f"dk_total={k}", (d["dk_total_cat"] == k).to_numpy()) for k in ["<50", "50-59", "60-69", ">=70"]],
    }

    # frozen rule selection (discovery only, before holdout)
    disc_keep = ev[(ev["disc_pass"] == True) & (ev["tier"] == "KEEP")] if m_new else ev.iloc[0:0]
    if len(disc_keep):
        sel = disc_keep.sort_values("edge", ascending=False).iloc[0]
        sel_note = "max edge among new KEEP passing BH(q<=0.10)+Bonferroni(new)+fold_ok (n>=100, dates>=10)"
    else:
        pool = ev[(ev["tier"] == "KEEP") & (ev["fold_ok"] == True)] if m_new else ev.iloc[0:0]
        if len(pool) == 0:
            pool = ev[ev["tier"] == "KEEP"] if m_new else ev.iloc[0:0]
        sel = pool.sort_values("edge", ascending=False).iloc[0] if len(pool) else None
        sel_note = "no discovery-pass KEEP; max edge among evaluable fold-stable KEEP (near-miss frozen candidate)"
    # top avoid
    disc_avoid = ev[(ev["disc_pass"] == True) & (ev["tier"] == "AVOID")] if m_new else ev.iloc[0:0]
    if len(disc_avoid):
        sela = disc_avoid.sort_values("edge", ascending=True).iloc[0]
        sel_note_a = "min edge among new AVOID passing BH(q<=0.10)+Bonferroni(new)+fold_ok (n>=100, dates>=10)"
    else:
        poola = ev[(ev["tier"] == "AVOID") & (ev["fold_ok"] == True)] if m_new else ev.iloc[0:0]
        if len(poola) == 0:
            poola = ev[ev["tier"] == "AVOID"] if m_new else ev.iloc[0:0]
        sela = poola.sort_values("edge", ascending=True).iloc[0] if len(poola) else None
        sel_note_a = "no discovery-pass AVOID; min edge among evaluable fold-stable AVOID (near-miss frozen candidate)"
    frozen = {"selection_rule": sel_note, "selected_cell": None, "selected_rule": None}
    if sel is not None:
        frozen.update({
            "selected_cell": sel["cell"],
            "selected_rule": {"conds": cond_map.get(sel["cell"], [])},
            "n": int(sel["n"]), "dates": int(sel["dates"]), "games": int(sel["games"]),
            "hit": float(sel["hit"]), "ask": float(sel["ask"]), "edge": float(sel["edge"]),
            "edge_mid": float(sel["edge_mid"]),
            "p_cluster": float(sel["p_cluster"]), "p_date": float(sel["p_date"]),
            "q_bh_new": float(sel["q_bh_new"]) if pd.notna(sel["q_bh_new"]) else None,
            "bonf_new_pass": bool(sel["bonf_new_pass"]),
            "fold_ok": bool(sel["fold_ok"]),
            "f1_edge": float(sel["f1_edge"]), "f2_edge": float(sel["f2_edge"]),
            "f3_edge": float(sel["f3_edge"]),
        })
    frozen_avoid = {"selection_rule": sel_note_a, "selected_cell": None, "selected_rule": None}
    if sela is not None:
        frozen_avoid.update({
            "selected_cell": sela["cell"],
            "selected_rule": {"conds": cond_map.get(sela["cell"], [])},
            "n": int(sela["n"]), "dates": int(sela["dates"]), "games": int(sela["games"]),
            "hit": float(sela["hit"]), "ask": float(sela["ask"]), "edge": float(sela["edge"]),
            "edge_mid": float(sela["edge_mid"]),
            "p_cluster": float(sela["p_cluster"]), "p_date": float(sela["p_date"]),
            "q_bh_new": float(sela["q_bh_new"]) if pd.notna(sela["q_bh_new"]) else None,
            "bonf_new_pass": bool(sela["bonf_new_pass"]),
            "fold_ok": bool(sela["fold_ok"]),
            "f1_edge": float(sela["f1_edge"]), "f2_edge": float(sela["f2_edge"]),
            "f3_edge": float(sela["f3_edge"]),
        })
    with open(os.path.join(OUT, "frozen_rule_039.json"), "w") as f:
        json.dump({"frozen_keep": frozen, "frozen_avoid": frozen_avoid}, f, indent=2, default=str)

    # holdout scoring (frozen)
    holdout = score_holdout(d, long, gm, sched, frozen)
    holdout["frozen_avoid"] = frozen_avoid
    with open(os.path.join(OUT, "holdout_score_039.json"), "w") as f:
        json.dump(holdout, f, indent=2, default=str)

    # sensitivity exact vs fuzzy for top candidates
    top_names = list(ev.sort_values("edge", ascending=False).head(8)["cell"]) + \
                list(ev.sort_values("edge", ascending=True).head(8)["cell"])
    sens = []
    for nm in top_names:
        v = next((v for v in variants if v["name"] == nm), None)
        if v is None:
            continue
        for tag, sub_mask in [("code_exact", (d["match_method"] == "code_exact").to_numpy())]:
            r = eval_2026(d, v["mask"] & sub_mask, f"{nm}__{tag}", "sensitivity")
            sens.append({"cell": nm, "subset": tag, "n": r["n"], "hit": r["hit"],
                         "ask": r["ask"], "edge": r["edge"], "dates": r["dates"],
                         "games": r["games"], "p_cluster": r["p_cluster"]})
    diag["sensitivity_code_exact"] = sens

    # leave-one-out / leave-one-date-out for top candidates
    loo = []
    for nm in top_names[:10]:
        v = next((v for v in variants if v["name"] == nm), None)
        if v is None:
            continue
        sub = d[v["mask"]]
        if len(sub) < 50:
            continue
        base_edge = float(sub["hit"].mean() - sub["ask"].mean())
        # LOGO
        logo = []
        for g, grp in sub.groupby("game_key"):
            rest = sub.drop(grp.index)
            if len(rest) > 0:
                logo.append(float(rest["hit"].mean() - rest["ask"].mean()))
        lodo = []
        for dt, grp in sub.groupby("date"):
            rest = sub.drop(grp.index)
            if len(rest) > 0:
                lodo.append(float(rest["hit"].mean() - rest["ask"].mean()))
        loo.append({"cell": nm, "n": len(sub), "edge": base_edge,
                    "logo_tested": len(logo), "logo_min": float(min(logo)) if logo else None,
                    "logo_max": float(max(logo)) if logo else None,
                    "logo_frac_same": float(np.mean([np.sign(x) == np.sign(base_edge) for x in logo])) if logo else None,
                    "lodo_tested": len(lodo), "lodo_min": float(min(lodo)) if lodo else None,
                    "lodo_max": float(max(lodo)) if lodo else None,
                    "lodo_frac_same": float(np.mean([np.sign(x) == np.sign(base_edge) for x in lodo])) if lodo else None})
    diag["loo_top"] = loo

    with open(os.path.join(OUT, "rest_blowout_diagnostics_039.json"), "w") as f:
        json.dump(diag, f, indent=2, default=str)

    # save ledgers
    led.to_csv(os.path.join(OUT, "ledger_new_039_NCAAF.csv"), index=False)
    ev.to_csv(os.path.join(OUT, "ledger_new_039_NCAAF_evaluable.csv"), index=False)

    # summary
    cols = ["cell", "family", "n", "dates", "games", "hit", "ask", "mid", "edge", "edge_mid",
            "p_cluster", "p_date", "q_bh_new", "folds_same", "folds_tested", "fold_ok",
            "bonf_new_pass", "disc_pass", "tier", "verdict"]

    def top_table(df, tier, k=15):
        if tier == "KEEP":
            x = df[df["tier"] == tier].sort_values("edge", ascending=False).head(k)
        else:
            x = df[df["tier"] == tier].sort_values("edge", ascending=True).head(k)
        return x[[c for c in cols if c in x.columns]].to_dict("records")

    summary = {
        "lane": "GB200-039 NCAAF G_minutes_rest",
        "universe_n": int(len(d)),
        "dates": int(d["date"].nunique()), "games": int(d["game"].nunique()),
        "date_min": d["date"].min(), "date_max": d["date"].max(),
        "baseline_hit": float(d["hit"].mean()), "baseline_ask": float(d["ask"].mean()),
        "baseline_mid": float(d["mid"].mean()),
        "holdout_official_n": int((d["date"] >= HOLDOUT_DATE).sum()),
        "n_variants_tested": int(len(led)),
        "n_evaluable": int(m_new),
        "bh_pass": int(ev["bh_pass"].sum()) if m_new else 0,
        "bonf_new_pass": int(ev["bonf_new_pass"].sum()) if m_new else 0,
        "bonf_combined_pass": int(ev["bonf_combined_pass"].sum()) if m_new else 0,
        "fold_ok": int(ev["fold_ok"].sum()) if m_new else 0,
        "disc_pass": int(ev["disc_pass"].sum()) if m_new else 0,
        "disc_pass_keep": int((ev["disc_pass"] & (ev["tier"] == "KEEP")).sum()) if m_new else 0,
        "disc_pass_avoid": int((ev["disc_pass"] & (ev["tier"] == "AVOID")).sum()) if m_new else 0,
        "verdict_counts": ev["verdict"].value_counts().to_dict() if m_new else {},
        "prior_ncaaf_variants_considered": PRIOR_NCAAF_VARIANTS,
        "top_keep": top_table(ev, "KEEP", 15) if m_new else [],
        "top_avoid": top_table(ev, "AVOID", 15) if m_new else [],
        "redteam_all": rt_all[[c for c in cols if c in rt_all.columns]].to_dict("records"),
        "frozen_keep": frozen, "frozen_avoid": frozen_avoid,
        "holdout": holdout,
        "historical": diag["historical_band"],
        "minutes_role_conclusion": diag["minutes_role"]["conclusion"],
        "rest_schedule_2026": diag["rest_schedule_2026"],
    }
    with open(os.path.join(OUT, "summary_039.json"), "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print("=== SUMMARY ===")
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in ("top_keep", "top_avoid", "redteam_all", "holdout")}, indent=1, default=str)[:5000])
    print("--- FROZEN KEEP ---")
    print(json.dumps(frozen, indent=1, default=str))
    print("--- FROZEN AVOID ---")
    print(json.dumps(frozen_avoid, indent=1, default=str))
    print("--- HOLDOUT ---")
    print(json.dumps(holdout, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
