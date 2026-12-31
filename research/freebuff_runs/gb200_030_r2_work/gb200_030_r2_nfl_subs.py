#!/usr/bin/env python3
"""GB200-030-R2 — NFL F_submarkets refill pass 2.

New variants + red-team of prior NFL sub-market candidates.
NFL only. U1 = real_distinct_legs (real Kalshi ticket legs 0.80-0.95, holdout is_holdout==1).
U2 = kalshi_legs_85_95 (real Kalshi 85-95 pregame asks, max date 2026-12-26, no holdout).
U3 = fs_parlay_legs (book_contract consensus ask 0.80-0.95, supporting only, no holdout).

Research only: no DB opens, no bets, no orders, no git operations.
"""
import os, json, glob, re
import numpy as np
import pandas as pd
import importlib.util

ROOT = "/workspace/master-betting"
INP = os.path.join(ROOT, "research", "gb200_zero_miss", "inputs")
OUT = os.path.join(ROOT, "research", "freebuff_runs", "gb200_030_r2_work", "out")
os.makedirs(OUT, exist_ok=True)
HOLDOUT_START = "2026-12-28"
BH_Q = 0.10
B = 2000
SEED = 20261230

# Reuse R1 evaluation helpers (read-only import; main guarded).
spec = importlib.util.spec_from_file_location(
    "r1sub", os.path.join(ROOT, "research", "freebuff_runs", "gb200_030_work", "gb200_030_f_submarkets.py"))
R1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R1)

ALIASES = R1.ALIASES
parse_game_teams = R1.parse_game_teams
evaluate_universe = R1.evaluate_universe
bh_qvalues = R1.bh_qvalues
sign = R1.sign


def load_u1():
    cols = ["market_ticker", "side", "series", "sport", "mtype", "mtype2", "prot",
            "price", "model_p", "cal_p", "player", "game_key", "live", "lead_h",
            "n_tickets", "placed", "placed_date", "hit", "is_holdout",
            "injury_status", "subject_team", "rest_days", "b2b", "abs_spread",
            "base_l5_min", "base_start_rate_l10"]
    df = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"),
                         columns=cols, filters=[("sport", "==", "nfl")]).copy()
    df["line_tok"] = df["market_ticker"].str.split("-").str[-1]
    df["line_num"] = pd.to_numeric(df["line_tok"], errors="coerce")
    for mt in ["spread", "team_total"]:
        mk = df["mtype"] == mt
        df.loc[mk, "line_num"] = pd.to_numeric(
            df.loc[mk, "line_tok"].str.extract(r"(\d+)")[0], errors="coerce")
    df = df[(df["price"] >= 0.80) & (df["price"] <= 0.95)].copy()
    # new derived features
    df["prot_bool"] = df["prot"].astype(str).str.lower().isin(["true", "1", "prot", "yes"])
    df["lead_h"] = pd.to_numeric(df["lead_h"], errors="coerce")
    df["model_gap"] = pd.to_numeric(df["model_p"], errors="coerce") - df["price"]
    df["cal_gap"] = pd.to_numeric(df["cal_p"], errors="coerce") - df["price"]
    df["series_prot"] = df["series"].astype(str).str.endswith("PROT")
    # player line-menu position within game/player/series (distinct lines in U1)
    pl = df[df["player"].notna()].copy()
    g = pl.groupby(["game_key", "player", "series"])["line_num"]
    pl["pl_min"] = g.transform("min")
    pl["pl_max"] = g.transform("max")
    pl["pl_n"] = g.transform("nunique")
    for c in ["pl_min", "pl_max", "pl_n"]:
        df[c] = np.nan
    df.loc[pl.index, ["pl_min", "pl_max", "pl_n"]] = pl[["pl_min", "pl_max", "pl_n"]]
    df["pl_single"] = (df["pl_n"] == 1) & df["player"].notna()
    df["at_min_ex"] = (df["pl_n"] > 1) & (df["line_num"] == df["pl_min"])
    df["at_max_ex"] = (df["pl_n"] > 1) & (df["line_num"] == df["pl_max"])
    return df


def load_u2():
    k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    kn = k[k["sport"].astype(str).str.upper() == "NFL"].copy()
    kn["series"] = kn["kalshi_ticker"].str.split("-").str[0]
    kn["line_tok"] = kn["kalshi_ticker"].str.split("-").str[-1]
    kn["line_num"] = pd.to_numeric(kn["line_tok"], errors="coerce")
    spr = kn["series"] == "KXNFLSPREAD"
    kn.loc[spr, "line_num"] = pd.to_numeric(
        kn.loc[spr, "line_tok"].str.extract(r"(\d+)")[0], errors="coerce")
    kn["width"] = (kn["ask"] - kn["bid"]).round(3)
    kn["game_legs"] = kn.groupby("game")["game"].transform("size")
    kn["player_lines"] = kn.groupby(["game", "player", "series"])["kalshi_ticker"].transform("nunique")
    # schedule join (read-only raw NFL schedule CSV)
    g = pd.read_csv(
        os.path.join(ROOT, "data", "raw", "nfl_games.csv"),
        usecols=["season", "game_type", "gameday", "away_team", "home_team",
                 "spread_line", "total_line"],
        low_memory=False,
    )
    g26 = g[(g["season"] == 2026) & (g["game_type"] == "REG")].copy()
    g26["gdate"] = pd.to_datetime(g26["gameday"])
    g26 = g26.rename(columns={"away_team": "away", "home_team": "home"})
    g26 = g26[["gdate", "away", "home", "spread_line", "total_line"]]
    kn["gfull"] = kn["game"].str.replace("NFL:", "", regex=False)
    teams = kn["gfull"].map(parse_game_teams)
    kn["away"] = [t[0] for t in teams]
    kn["home"] = [t[1] for t in teams]
    kn["gdate"] = pd.to_datetime(kn["gfull"].str[:7], format="%y%b%d")
    kn = kn.merge(g26, on=["gdate", "away", "home"], how="left")
    kn["abs_spread"] = kn["spread_line"].abs()
    # derived new features
    kn["is_home"] = kn["team"].notna() & (kn["team"] == kn["home"])
    kn["is_away"] = kn["team"].notna() & (kn["team"] != kn["home"])
    # team spread (assume spread_line is home team spread; negative = home fav)
    kn["team_spread"] = np.where(kn["team"] == kn["home"], kn["spread_line"], -kn["spread_line"])
    kn["team_fav"] = pd.notna(kn["team_spread"]) & (kn["team_spread"] < 0)
    kn["team_dog"] = pd.notna(kn["team_spread"]) & (kn["team_spread"] > 0)
    pl = kn[kn["player"].notna()].copy()
    g2 = pl.groupby(["game", "player", "series"])["line_num"]
    pl["pl_min"] = g2.transform("min")
    pl["pl_max"] = g2.transform("max")
    pl["pl_med"] = g2.transform("median")
    pl["pl_n"] = g2.transform("nunique")
    for c in ["pl_min", "pl_max", "pl_med", "pl_n"]:
        kn[c] = np.nan
    kn.loc[pl.index, ["pl_min", "pl_max", "pl_med", "pl_n"]] = pl[["pl_min", "pl_max", "pl_med", "pl_n"]]
    kn["pl_single"] = (kn["pl_n"] == 1) & kn["player"].notna()
    kn["at_min"] = (kn["pl_n"] > 1) & (kn["line_num"] == kn["pl_min"])
    kn["at_max"] = (kn["pl_n"] > 1) & (kn["line_num"] == kn["pl_max"])
    kn["line_dist_med"] = (kn["line_num"] - kn["pl_med"]).abs()
    kn["month"] = kn["date"].astype(str).str[:7]
    return kn


def load_u3():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair", "hit",
            "f_abs_spread", "f_total", "f_wind", "f_temp", "f_snap", "f_route",
            "f_target_share", "f_wopr", "f_line_vs_modal", "f_alt_line",
            "f_implied", "f_rest", "f_spread", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te"]
    df = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"),
                         columns=cols, filters=[("sport", "==", "NFL")]).copy()
    df = df[(df["ask"] >= 0.80) & (df["ask"] <= 0.95)].copy()
    df["alt_depth"] = df["f_line_vs_modal"].abs()
    df["imp_share"] = df["f_implied"] / df["f_total"]
    df["opp_imp"] = df["f_total"] - df["f_implied"]
    df["fav"] = df["f_spread"] < 0
    df["dog"] = df["f_spread"] > 0
    df["route_snap"] = df["f_route"] / df["f_snap"].clip(lower=0.1)
    med_alt = df.groupby("market")["f_alt_line"].transform("median")
    df["alt_ratio"] = df["f_alt_line"] / med_alt.clip(lower=1.0)
    return df


# ----------------------------------------------------------------------------- variant lists
def u1_variants():
    V = []
    def add(rule, fn, relation="new"):
        V.append(dict(id=f"U1R2-{len(V)+1:02d}", universe="U1", relation=relation,
                      rule=rule, mask=fn))
    # A. lead_h (early vs late lines) -- new thresholds >8h, <=0.6h + interactions
    add("lead_h>8 & side=no", lambda d: (d.lead_h > 8) & (d.side == "no"))
    add("lead_h>8 & side=yes", lambda d: (d.lead_h > 8) & (d.side == "yes"))
    add("lead_h>8 & price>=0.90", lambda d: (d.lead_h > 8) & (d.price >= 0.90))
    add("lead_h>8 & mtype=prop_recyds", lambda d: (d.lead_h > 8) & (d.mtype == "prop_recyds"))
    add("lead_h<=0.6 & side=no", lambda d: (d.lead_h <= 0.6) & (d.side == "no"))
    add("lead_h<=0.6 & side=yes", lambda d: (d.lead_h <= 0.6) & (d.side == "yes"))
    add("lead_h<=0.6 & price<0.90", lambda d: (d.lead_h <= 0.6) & (d.price < 0.90))
    add("lead_h<=1 & mtype=prop_recyds", lambda d: (d.lead_h <= 1) & (d.mtype == "prop_recyds"))
    add("lead_h<=1 & price>=0.90 & side=no",
        lambda d: (d.lead_h <= 1) & (d.price >= 0.90) & (d.side == "no"))
    add("lead_h>3 & price>=0.90 & side=no",
        lambda d: (d.lead_h > 3) & (d.price >= 0.90) & (d.side == "no"))
    # B. model / calibration continuous gaps (new; prior used present/missing/<price only)
    add("model_gap>0", lambda d: d.model_gap > 0)
    add("model_gap>0 & side=no", lambda d: (d.model_gap > 0) & (d.side == "no"))
    add("model_gap>0 & price<0.90", lambda d: (d.model_gap > 0) & (d.price < 0.90))
    add("model_gap>=0.05", lambda d: d.model_gap >= 0.05)
    add("model_gap<=-0.05", lambda d: d.model_gap <= -0.05)
    add("model_gap<=-0.05 & side=no", lambda d: (d.model_gap <= -0.05) & (d.side == "no"))
    add("model_gap<=-0.05 & mtype=prop_recyds",
        lambda d: (d.model_gap <= -0.05) & (d.mtype == "prop_recyds"))
    add("cal_gap>0", lambda d: d.cal_gap > 0)
    add("cal_p>=0.90 & price<0.90", lambda d: (d.cal_p >= 0.90) & (d.price < 0.90))
    # C. sub-market series / PROT / TD (new combos)
    add("series_prot & side=yes", lambda d: d.series_prot & (d.side == "yes"))
    add("series_prot & side=no", lambda d: d.series_prot & (d.side == "no"))
    add("series_prot & price<0.90", lambda d: d.series_prot & (d.price < 0.90))
    add("series_prot & side=yes & price<0.90",
        lambda d: d.series_prot & (d.side == "yes") & (d.price < 0.90))
    add("mtype=prop_td & price<0.90", lambda d: (d.mtype == "prop_td") & (d.price < 0.90))
    add("mtype=prop_td & price>=0.90", lambda d: (d.mtype == "prop_td") & (d.price >= 0.90))
    add("mtype=prop_td & prot=false", lambda d: (d.mtype == "prop_td") & (~d.prot_bool))
    add("mtype=prop_td & live=false & side=no",
        lambda d: (d.mtype == "prop_td") & (d.live == False) & (d.side == "no"))
    # D. player line-menu position (new derived feature in U1)
    add("pl_single & side=no", lambda d: d.pl_single & (d.side == "no"))
    add("pl_single & side=yes", lambda d: d.pl_single & (d.side == "yes"))
    add("pl_single & mtype=prop_recyds & side=yes",
        lambda d: d.pl_single & (d.mtype == "prop_recyds") & (d.side == "yes"))
    add("at_min_ex & side=yes", lambda d: d.at_min_ex & (d.side == "yes"))
    add("at_max_ex & side=no", lambda d: d.at_max_ex & (d.side == "no"))
    add("at_max_ex & mtype=prop_recyds & side=no",
        lambda d: d.at_max_ex & (d.mtype == "prop_recyds") & (d.side == "no"))
    # E. red-team of prior U1 candidates with new features
    add("mtype=prop_recyds & line<=25 & side=yes & prot=false",
        lambda d: (d.mtype == "prop_recyds") & (d.line_num <= 25) & (d.side == "yes") & (~d.prot_bool),
        relation="redteam_refines:GB200-030-U1-02")
    add("mtype=prop_recyds & line<=25 & side=yes & price<0.85",
        lambda d: (d.mtype == "prop_recyds") & (d.line_num <= 25) & (d.side == "yes") & (d.price < 0.85),
        relation="redteam_refines:GB200-030-U1-02/U1-35")
    add("mtype=prop_recyds & line<=25 & side=yes & live=false",
        lambda d: (d.mtype == "prop_recyds") & (d.line_num <= 25) & (d.side == "yes") & (d.live == False),
        relation="redteam_refines:GB200-030-U1-02")
    add("mtype=prop_recyds & line>=60 & side=no & prot=false",
        lambda d: (d.mtype == "prop_recyds") & (d.line_num >= 60) & (d.side == "no") & (~d.prot_bool),
        relation="redteam_refines:GB200-030-U1-05")
    add("mtype=prop_recyds & line>=60 & side=no & live=false",
        lambda d: (d.mtype == "prop_recyds") & (d.line_num >= 60) & (d.side == "no") & (d.live == False),
        relation="redteam_refines:GB200-030-U1-05")
    add("prot=true & line<=25 & side=yes",
        lambda d: d.prot_bool & (d.line_num <= 25) & (d.side == "yes"),
        relation="redteam_refines:prot_avoid+line")
    add("prot=true & price<0.85 & side=yes",
        lambda d: d.prot_bool & (d.price < 0.85) & (d.side == "yes"),
        relation="redteam_refines:prot_avoid")
    add("live=false & side=no & mtype=prop_recyds",
        lambda d: (d.live == False) & (d.side == "no") & (d.mtype == "prop_recyds"),
        relation="redteam_refines:pregame_NO_keep")
    add("live=false & side=no & price>=0.90",
        lambda d: (d.live == False) & (d.side == "no") & (d.price >= 0.90),
        relation="redteam_refines:pregame_NO_keep")
    add("live=false & side=no & line>=60",
        lambda d: (d.live == False) & (d.side == "no") & (d.line_num >= 60),
        relation="redteam_refines:pregame_NO_keep")
    add("side=yes & price<=0.85",
        lambda d: (d.side == "yes") & (d.price <= 0.85),
        relation="redteam_refines:side_yes_avoid")
    add("side=yes & price<=0.85 & mtype=prop_recyds",
        lambda d: (d.side == "yes") & (d.price <= 0.85) & (d.mtype == "prop_recyds"),
        relation="redteam_refines:side_yes_avoid")
    add("side=yes & price<=0.85 & prot=true",
        lambda d: (d.side == "yes") & (d.price <= 0.85) & d.prot_bool,
        relation="redteam_refines:prot_avoid")
    add("lead_h>3 & side=no", lambda d: (d.lead_h > 3) & (d.side == "no"))
    add("lead_h>3 & price>=0.90", lambda d: (d.lead_h > 3) & (d.price >= 0.90))
    return V


def u2_variants():
    V = []
    def add(rule, fn, relation="new"):
        V.append(dict(id=f"U2R2-{len(V)+1:02d}", universe="U2", relation=relation,
                      rule=rule, mask=fn))
    # A. alt-line menu position (new derived feature; not in T5/prior NFL lanes)
    add("at_min & side=yes", lambda d: d.at_min & (d.side == "yes"))
    add("at_min & side=no", lambda d: d.at_min & (d.side == "no"))
    add("at_max & side=no", lambda d: d.at_max & (d.side == "no"))
    for s in ["KXNFLRECYDS", "KXNFLREC", "KXNFLRSHYDS", "KXNFLPASSYDS"]:
        add(f"at_min & side=yes & series={s}",
            lambda d, s=s: d.at_min & (d.side == "yes") & (d.series == s))
        add(f"at_max & side=no & series={s}",
            lambda d, s=s: d.at_max & (d.side == "no") & (d.series == s))
    add("pl_single & side=no", lambda d: d.pl_single & (d.side == "no"))
    add("pl_single & side=yes", lambda d: d.pl_single & (d.side == "yes"))
    add("pl_single & series=KXNFLRECYDS & side=no",
        lambda d: d.pl_single & (d.series == "KXNFLRECYDS") & (d.side == "no"))
    add("at_min & side=yes & ask<=0.89",
        lambda d: d.at_min & (d.side == "yes") & (d.ask <= 0.89))
    add("at_min & side=no & ask>=0.91",
        lambda d: d.at_min & (d.side == "no") & (d.ask >= 0.91))
    add("at_max & side=no & ask>=0.93",
        lambda d: d.at_max & (d.side == "no") & (d.ask >= 0.93))
    # B. home/away (new; not in T5/prior NFL lanes)
    add("is_home & side=no", lambda d: d.is_home & (d.side == "no"))
    add("is_home & side=yes", lambda d: d.is_home & (d.side == "yes"))
    add("is_away & side=no", lambda d: d.is_away & (d.side == "no"))
    add("is_away & side=yes", lambda d: d.is_away & (d.side == "yes"))
    for s in ["KXNFLRECYDS", "KXNFLREC", "KXNFLPASSYDS"]:
        add(f"is_home & side=yes & series={s}",
            lambda d, s=s: d.is_home & (d.side == "yes") & (d.series == s))
    for s in ["KXNFLRECYDS", "KXNFLREC", "KXNFLRSHYDS"]:
        add(f"is_home & side=no & series={s}",
            lambda d, s=s: d.is_home & (d.side == "no") & (d.series == s))
    add("is_home & side=yes & quote<=15",
        lambda d: d.is_home & (d.side == "yes") & (d.quote_minutes_before_start <= 15))
    add("is_home & side=yes & quote>15",
        lambda d: d.is_home & (d.side == "yes") & (d.quote_minutes_before_start > 15))
    # C. game context from read-only schedule join (favorite/underdog, spread, total)
    add("team_fav & side=no", lambda d: d.team_fav & (d.side == "no"))
    add("team_fav & side=yes", lambda d: d.team_fav & (d.side == "yes"))
    add("team_dog & side=no", lambda d: d.team_dog & (d.side == "no"))
    add("team_dog & side=yes", lambda d: d.team_dog & (d.side == "yes"))
    add("team_fav & side=yes & series=KXNFLRECYDS",
        lambda d: d.team_fav & (d.side == "yes") & (d.series == "KXNFLRECYDS"))
    add("team_fav & side=yes & series=KXNFLREC",
        lambda d: d.team_fav & (d.side == "yes") & (d.series == "KXNFLREC"))
    add("team_dog & side=no & series=KXNFLRECYDS",
        lambda d: d.team_dog & (d.side == "no") & (d.series == "KXNFLRECYDS"))
    add("team_dog & side=no & series=KXNFLRSHYDS",
        lambda d: d.team_dog & (d.side == "no") & (d.series == "KXNFLRSHYDS"))
    add("team_fav & total>=47 & side=no",
        lambda d: d.team_fav & (d.total_line >= 47) & (d.side == "no"))
    add("abs_spread>=14 & side=no", lambda d: (d.abs_spread >= 14) & (d.side == "no"))
    add("abs_spread>=14 & side=yes", lambda d: (d.abs_spread >= 14) & (d.side == "yes"))
    add("abs_spread>=14 & series=KXNFLRECYDS & side=no",
        lambda d: (d.abs_spread >= 14) & (d.series == "KXNFLRECYDS") & (d.side == "no"))
    add("abs_spread<=3 & series=KXNFLPASSYDS & side=no",
        lambda d: (d.abs_spread <= 3) & (d.series == "KXNFLPASSYDS") & (d.side == "no"))
    add("abs_spread>=10 & series=KXNFLPASSYDS & side=no",
        lambda d: (d.abs_spread >= 10) & (d.series == "KXNFLPASSYDS") & (d.side == "no"))
    add("abs_spread>=7 & series=KXNFLPASSYDS & side=yes",
        lambda d: (d.abs_spread >= 7) & (d.series == "KXNFLPASSYDS") & (d.side == "yes"))
    add("total>=47 & series=KXNFLPASSYDS & side=no",
        lambda d: (d.total_line >= 47) & (d.series == "KXNFLPASSYDS") & (d.side == "no"))
    add("total>=47 & series=KXNFLPASSYDS & side=yes",
        lambda d: (d.total_line >= 47) & (d.series == "KXNFLPASSYDS") & (d.side == "yes"))
    add("total<=41 & series=KXNFLRSHYDS & side=no",
        lambda d: (d.total_line <= 41) & (d.series == "KXNFLRSHYDS") & (d.side == "no"))
    add("total<=41 & series=KXNFLREC & side=yes",
        lambda d: (d.total_line <= 41) & (d.series == "KXNFLREC") & (d.side == "yes"))
    add("total>=47 & series=KXNFLRECYDS & side=yes",
        lambda d: (d.total_line >= 47) & (d.series == "KXNFLRECYDS") & (d.side == "yes"))
    # D. red-team T5 w208 BH candidate: player_yes & (15,60] with NEW features/series/splits
    w = "(d.quote_minutes_before_start > 15) & (d.quote_minutes_before_start <= 60)"
    rel = "redteam_refines:T5_w208_player_yes_time15_60"
    add("player_yes & time15-60 & series=KXNFLRECYDS",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & (d.series == "KXNFLRECYDS"), relation=rel)
    add("player_yes & time15-60 & series=KXNFLREC",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & (d.series == "KXNFLREC"), relation=rel)
    add("player_yes & time15-60 & series=KXNFLRSHYDS",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & (d.series == "KXNFLRSHYDS"), relation=rel)
    add("player_yes & time15-60 & series=KXNFLPASSYDS",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & (d.series == "KXNFLPASSYDS"), relation=rel)
    add("player_yes & time15-60 & at_min",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & d.at_min, relation=rel)
    add("player_yes & time15-60 & at_max",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & d.at_max, relation=rel)
    add("player_yes & time15-60 & is_home",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & d.is_home, relation=rel)
    add("player_yes & time15-60 & team_fav",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & d.team_fav, relation=rel)
    add("player_yes & time15-60 & abs_spread>=7",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & (d.abs_spread >= 7), relation=rel)
    add("player_yes & time15-60 & total>=47",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & (d.total_line >= 47), relation=rel)
    add("player_yes & time15-60 & width>=2c",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & (d.width >= 0.02), relation=rel)
    add("player_yes & time15-60 & ask<=0.89",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & (d.ask <= 0.89), relation=rel)
    add("player_yes & time15-20",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 20), relation=rel)
    add("player_yes & time20-30",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 20) &
        (d.quote_minutes_before_start <= 30), relation=rel)
    add("player_yes & time20-30 & at_min",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 20) &
        (d.quote_minutes_before_start <= 30) & d.at_min, relation=rel)
    add("side=yes & time20-30",
        lambda d: (d.side == "yes") & (d.quote_minutes_before_start > 20) &
        (d.quote_minutes_before_start <= 30), relation=rel)
    # E. red-team prior U2 candidates with new features
    relr = "redteam_refines:prior_U2_RECYDS_line<=25_yes"
    add("RECYDS line<=25 & side=yes & is_home",
        lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & d.is_home,
        relation=relr)
    add("RECYDS line<=25 & side=yes & team_fav",
        lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & d.team_fav,
        relation=relr)
    add("RECYDS line<=25 & side=yes & ask<=0.89",
        lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & (d.ask <= 0.89),
        relation=relr)
    add("RECYDS line<=25 & side=yes & width>=2c",
        lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & (d.width >= 0.02),
        relation=relr)
    add("RECYDS line<=25 & side=yes & quote<=15",
        lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") &
        (d.quote_minutes_before_start <= 15), relation=relr)
    add("RECYDS line<=25 & side=yes & quote>15",
        lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") &
        (d.quote_minutes_before_start > 15), relation=relr)
    relp = "redteam_refines:prior_U2_PASSYDS_line<=200_yes"
    add("PASSYDS line<=200 & side=yes & is_home",
        lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") & d.is_home,
        relation=relp)
    add("PASSYDS line<=200 & side=yes & team_fav",
        lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") & d.team_fav,
        relation=relp)
    add("PASSYDS line<=200 & side=yes & ask<=0.89",
        lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") & (d.ask <= 0.89),
        relation=relp)
    add("PASSYDS line<=200 & side=yes & width>=2c",
        lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") & (d.width >= 0.02),
        relation=relp)
    add("PASSYDS line<=200 & side=yes & at_min",
        lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") & d.at_min,
        relation=relp)
    relq = "redteam_refines:prior_U2_quote_at_25m_yes"
    add("quote_at_25m & side=yes & series=KXNFLRECYDS",
        lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 25, atol=0.6) &
        (d.side.to_numpy() == "yes") & (d.series.to_numpy() == "KXNFLRECYDS"), relation=relq)
    add("quote_at_25m & side=yes & is_home",
        lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 25, atol=0.6) &
        (d.side.to_numpy() == "yes") & (d.is_home.to_numpy(dtype=bool)), relation=relq)
    add("quote_at_25m & side=yes & at_min",
        lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 25, atol=0.6) &
        (d.side.to_numpy() == "yes") & (d.at_min.to_numpy(dtype=bool)), relation=relq)
    add("quote_at_25m & side=yes & width>=2c",
        lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 25, atol=0.6) &
        (d.side.to_numpy() == "yes") & (d.width.to_numpy() >= 0.02), relation=relq)
    rel30 = "redteam_refines:prior_U2_quote_at_30m_avoid"
    for s in ["KXNFLRECYDS", "KXNFLREC", "KXNFLRSHYDS"]:
        add(f"quote_at_30m & side=no & series={s}",
            lambda d, s=s: np.isclose(d.quote_minutes_before_start.to_numpy(), 30, atol=0.6) &
            (d.side.to_numpy() == "no") & (d.series.to_numpy() == s), relation=rel30)
    add("quote_at_30m & side=no & is_home",
        lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 30, atol=0.6) &
        (d.side.to_numpy() == "no") & (d.is_home.to_numpy(dtype=bool)), relation=rel30)
    # F. early vs late lines with new features
    add("quote>=60 & team_fav",
        lambda d: (d.quote_minutes_before_start >= 60) & d.team_fav)
    add("quote>=60 & is_home",
        lambda d: (d.quote_minutes_before_start >= 60) & d.is_home)
    add("quote>=60 & at_min & side=no",
        lambda d: (d.quote_minutes_before_start >= 60) & d.at_min & (d.side == "no"))
    add("quote>=60 & at_min & side=yes",
        lambda d: (d.quote_minutes_before_start >= 60) & d.at_min & (d.side == "yes"))
    add("quote<=15 & at_min & side=yes",
        lambda d: (d.quote_minutes_before_start <= 15) & d.at_min & (d.side == "yes"))
    add("quote<=15 & is_home & side=yes",
        lambda d: (d.quote_minutes_before_start <= 15) & d.is_home & (d.side == "yes"))
    add("quote<=15 & team_fav & side=no",
        lambda d: (d.quote_minutes_before_start <= 15) & d.team_fav & (d.side == "no"))
    # G. liquidity / width with new features
    add("width>=2c & KXNFLPASSYDS & side=yes",
        lambda d: (d.width >= 0.02) & (d.series == "KXNFLPASSYDS") & (d.side == "yes"))
    add("width>=2c & team_fav & side=no",
        lambda d: (d.width >= 0.02) & d.team_fav & (d.side == "no"))
    add("width>=2c & is_home & side=yes",
        lambda d: (d.width >= 0.02) & d.is_home & (d.side == "yes"))
    add("width>=3c & KXNFLRECYDS & side=yes",
        lambda d: (d.width >= 0.03) & (d.series == "KXNFLRECYDS") & (d.side == "yes"))
    # H. additional red-team contrasts for home/away and w208
    add("is_away & side=yes & series=KXNFLPASSYDS",
        lambda d: d.is_away & (d.side == "yes") & (d.series == "KXNFLPASSYDS"))
    add("is_home & side=yes & series=KXNFLRSHYDS",
        lambda d: d.is_home & (d.side == "yes") & (d.series == "KXNFLRSHYDS"))
    add("is_away & side=yes & series=KXNFLRSHYDS",
        lambda d: d.is_away & (d.side == "yes") & (d.series == "KXNFLRSHYDS"))
    add("player_yes & time15-60 & is_away",
        lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
        (d.quote_minutes_before_start <= 60) & d.is_away,
        relation="redteam_refines:T5_w208_player_yes_time15_60")
    add("quote_at_25m & side=yes & is_away",
        lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 25, atol=0.6) &
        (d.side.to_numpy() == "yes") & (d.is_away.to_numpy(dtype=bool)),
        relation="redteam_refines:prior_U2_quote_at_25m_yes")
    return V


def u3_variants():
    V = []
    def add(rule, fn, relation="new_derived"):
        V.append(dict(id=f"U3R2-{len(V)+1:02d}", universe="U3", relation=relation,
                      rule=rule, mask=fn))
    # A. favorite vs underdog (new; prior used f_abs_spread only)
    add("fav & side=NO", lambda d: d.fav & (d.side == "NO"))
    add("fav & side=YES", lambda d: d.fav & (d.side == "YES"))
    add("dog & side=NO", lambda d: d.dog & (d.side == "NO"))
    add("dog & side=YES", lambda d: d.dog & (d.side == "YES"))
    add("fav & market=player_reception_yds & NO",
        lambda d: d.fav & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("fav & market=player_receptions & NO",
        lambda d: d.fav & (d.market == "player_receptions") & (d.side == "NO"))
    add("fav & market=player_rush_yds & NO",
        lambda d: d.fav & (d.market == "player_rush_yds") & (d.side == "NO"))
    add("dog & market=player_reception_yds & NO",
        lambda d: d.dog & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("dog & market=player_receptions & YES",
        lambda d: d.dog & (d.market == "player_receptions") & (d.side == "YES"))
    add("fav & market=player_reception_yds & YES",
        lambda d: d.fav & (d.market == "player_reception_yds") & (d.side == "YES"))
    # B. derived implied share / opponent implied (new)
    add("imp_share>=0.55 & side=NO", lambda d: (d.imp_share >= 0.55) & (d.side == "NO"))
    add("imp_share<=0.45 & side=NO", lambda d: (d.imp_share <= 0.45) & (d.side == "NO"))
    add("imp_share>=0.55 & market=player_reception_yds & NO",
        lambda d: (d.imp_share >= 0.55) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("imp_share<=0.45 & market=player_reception_yds & NO",
        lambda d: (d.imp_share <= 0.45) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("imp_share>=0.55 & market=player_receptions & YES",
        lambda d: (d.imp_share >= 0.55) & (d.market == "player_receptions") & (d.side == "YES"))
    add("opp_imp>=25 & side=NO", lambda d: (d.opp_imp >= 25) & (d.side == "NO"))
    add("opp_imp<=17 & side=NO", lambda d: (d.opp_imp <= 17) & (d.side == "NO"))
    add("opp_imp>=25 & market=player_reception_yds & NO",
        lambda d: (d.opp_imp >= 25) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("opp_imp<=17 & market=player_receptions & YES",
        lambda d: (d.opp_imp <= 17) & (d.market == "player_receptions") & (d.side == "YES"))
    # C. signed line_vs_modal (new thresholds +/-1 vs prior +/-3, +0)
    add("f_line_vs_modal<=-1 & side=NO", lambda d: (d.f_line_vs_modal <= -1) & (d.side == "NO"))
    add("f_line_vs_modal>=1 & side=NO", lambda d: (d.f_line_vs_modal >= 1) & (d.side == "NO"))
    add("f_line_vs_modal<=-1 & market=player_reception_yds & NO",
        lambda d: (d.f_line_vs_modal <= -1) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("f_line_vs_modal>=1 & market=player_reception_yds & NO",
        lambda d: (d.f_line_vs_modal >= 1) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("f_line_vs_modal>=1 & market=player_receptions & YES",
        lambda d: (d.f_line_vs_modal >= 1) & (d.market == "player_receptions") & (d.side == "YES"))
    # D. rest new thresholds + combos
    add("f_rest<=6 & market=player_reception_yds & NO",
        lambda d: (d.f_rest <= 6) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("f_rest<=6 & market=player_receptions & NO",
        lambda d: (d.f_rest <= 6) & (d.market == "player_receptions") & (d.side == "NO"))
    add("f_rest>=13 & market=player_reception_yds & NO",
        lambda d: (d.f_rest >= 13) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("f_rest>=13 & side=NO", lambda d: (d.f_rest >= 13) & (d.side == "NO"))
    # E. weather derived combos
    add("f_temp<=50 & f_wind>=10 & side=NO",
        lambda d: (d.f_temp <= 50) & (d.f_wind >= 10) & (d.side == "NO"))
    add("f_temp<=50 & f_wind>=10 & market=player_reception_yds & NO",
        lambda d: (d.f_temp <= 50) & (d.f_wind >= 10) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("f_temp>=70 & side=NO", lambda d: (d.f_temp >= 70) & (d.side == "NO"))
    add("f_temp>=70 & market=player_reception_yds & NO",
        lambda d: (d.f_temp >= 70) & (d.market == "player_reception_yds") & (d.side == "NO"))
    # F. position x market x side 3-way (new)
    add("f_is_wr==1 & market=player_receptions & YES",
        lambda d: (d.f_is_wr == 1) & (d.market == "player_receptions") & (d.side == "YES"))
    add("f_is_rb==1 & market=player_rush_yds & NO",
        lambda d: (d.f_is_rb == 1) & (d.market == "player_rush_yds") & (d.side == "NO"))
    add("f_is_te==1 & market=player_receptions & YES",
        lambda d: (d.f_is_te == 1) & (d.market == "player_receptions") & (d.side == "YES"))
    # G. derived route/snap ratio and alt-line ratio (new)
    add("route_snap>=0.6 & market=player_receptions & YES",
        lambda d: (d.route_snap >= 0.6) & (d.market == "player_receptions") & (d.side == "YES"))
    add("route_snap<=0.3 & market=player_reception_yds & NO",
        lambda d: (d.route_snap <= 0.3) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("alt_ratio>=1.5 & side=NO", lambda d: (d.alt_ratio >= 1.5) & (d.side == "NO"))
    add("alt_ratio<=0.5 & market=player_reception_yds & NO",
        lambda d: (d.alt_ratio <= 0.5) & (d.market == "player_reception_yds") & (d.side == "NO"))
    add("alt_ratio>=1.5 & market=player_receptions & NO",
        lambda d: (d.alt_ratio >= 1.5) & (d.market == "player_receptions") & (d.side == "NO"))
    return V


# ----------------------------------------------------------------------------- T5 / prior duplicate checks
def parse_interval(tok):
    tok = tok.strip()
    m = re.match(r"^\(([-\d.]+),\s*([-\d.]+)\]$", tok)
    if m:
        return float(m.group(1)), float(m.group(2))
    return None


def t5_mask(cell, df, universe):
    """Best-effort parse of a T5 sweep cell expression to a boolean mask; None if unsupported."""
    m = np.ones(len(df), dtype=bool)
    parts = cell.split("|")
    for part in parts:
        if "=" not in part:
            return None
        k, val = part.split("=", 1)
        if val.startswith("[") and val.endswith(")"):
            lo, hi = val[1:-1].split(",")
            lo, hi = float(lo), float(hi)
            if k == "band":
                col = "ask" if universe in ("U2", "U3") else "price"
                m &= (df[col].to_numpy() >= lo) & (df[col].to_numpy() < hi)
            else:
                return None
        elif val.startswith("(") and val.endswith("]"):
            iv = parse_interval(val)
            if iv is None:
                return None
            lo, hi = iv
            if k == "time":
                if universe != "U2":
                    return None
                m &= (df["quote_minutes_before_start"].to_numpy() > lo) & (df["quote_minutes_before_start"].to_numpy() <= hi)
            elif k == "width":
                if universe != "U2":
                    return None
                m &= (df["width"].to_numpy() > lo) & (df["width"].to_numpy() <= hi)
            elif k == "lead":
                if universe != "U1":
                    return None
                m &= (df["lead_h"].to_numpy() > lo) & (df["lead_h"].to_numpy() <= hi)
            elif k == "band":
                col = "ask" if universe in ("U2", "U3") else "price"
                m &= (df[col].to_numpy() > lo) & (df[col].to_numpy() <= hi)
            else:
                return None
        else:
            if k == "side":
                m &= (df["side"].astype(str).to_numpy() == val)
            elif k == "stat_family":
                if universe != "U2":
                    return None
                m &= (df["stat_family"].astype(str).to_numpy() == val)
            elif k == "leg_type":
                if universe != "U2":
                    return None
                m &= (df["leg_type"].astype(str).to_numpy() == val)
            elif k == "month":
                if "month" not in df.columns:
                    return None
                m &= (df["month"].astype(str).to_numpy() == val)
            elif k == "market":
                if universe == "U1":
                    m &= (df["series"].astype(str).to_numpy() == val)
                else:
                    return None
            elif k == "prot":
                if universe != "U1":
                    return None
                col = df["prot"].astype(str).str.lower()
                if val == "prot":
                    pm = col.isin(["true", "1", "prot", "yes"]).to_numpy()
                elif val == "unprot":
                    pm = col.isin(["false", "0", "unprot", "no"]).to_numpy()
                elif val == "unk":
                    pm = ~col.isin(["true", "1", "prot", "yes", "false", "0", "unprot", "no"]).to_numpy()
                else:
                    return None
                m &= pm
            elif k == "live_s":
                if universe != "U1":
                    return None
                lv = df["live"].astype(str).str.lower()
                if val == "pregame":
                    pm = lv.isin(["false", "0", "pregame"]).to_numpy()
                elif val == "live":
                    pm = lv.isin(["true", "1", "live"]).to_numpy()
                elif val == "unknown":
                    pm = ~lv.isin(["true", "1", "live", "false", "0", "pregame"]).to_numpy()
                else:
                    return None
                m &= pm
            else:
                return None
    return m


def load_t5_hashes(df, universe):
    files = sorted(glob.glob(os.path.join(ROOT, "research", "gb200_zero_miss", "outputs",
                                          "runpod", "T5_NFL_w*", "ledger_T5_NFL_w*.csv")))
    cells = set()
    for f in files:
        try:
            d = pd.read_csv(f, usecols=["cell"])
            cells.update(d["cell"].astype(str).unique())
        except Exception:
            continue
    hashes = {}
    skipped = 0
    for c in cells:
        try:
            mask = t5_mask(c, df, universe)
        except Exception:
            mask = None
        if mask is None:
            skipped += 1
            continue
        if int(mask.sum()) == 0:
            continue
        hashes[np.packbits(mask).tobytes()] = c
    return hashes, len(cells), skipped


def load_prior_rule_strings():
    pats = [
        "research/freebuff_runs/00_FBQ-GB200-025_work/gb200_025_final_ledger.csv",
        "research/freebuff_runs/gb200_025_r1_work/out/r1_final_ledger.csv",
        "research/freebuff_runs/00_FBQ-GB200-026-R1_nfl_B_nearlocks_work/*ledger.csv",
        "research/freebuff_runs/00_FBQ-GB200-026-R2_nfl_B_nearlocks_work/*ledger.csv",
        "research/freebuff_runs/gb200_028_work/out/*ledger.csv",
        "research/freebuff_runs/gb200_028_r2_work/out/*ledger.csv",
        "research/freebuff_runs/00_FBQ-GB200-031_work/*.csv",
        "research/freebuff_runs/00_FBQ-GB200-031-R1_refill1_work/*.csv",
        "research/freebuff_runs/gb200_032_work/out/*ledger*.csv",
        "research/freebuff_runs/gb200_030_work/out/gb200_030_variant_ledger.csv",
    ]
    out = set()
    for p in pats:
        for f in glob.glob(os.path.join(ROOT, p)):
            try:
                d = pd.read_csv(f, low_memory=False)
            except Exception:
                continue
            for col in ["rule", "variant"]:
                if col in d.columns:
                    out.update(d[col].astype(str).str.strip().str.lower().unique())
    return out


def main():
    rng = np.random.default_rng(SEED)
    u1_all = load_u1()
    u2_all = load_u2()
    u3_all = load_u3()

    u2_dates_max = str(u2_all["date"].max())
    u3_dates_max = str(u3_all["date"].max())
    assert u2_dates_max < HOLDOUT_START, f"U2 has rows on/after holdout: {u2_dates_max}"
    assert u3_dates_max < HOLDOUT_START, f"U3 has rows on/after holdout: {u3_dates_max}"

    u1_disc = u1_all[u1_all["is_holdout"] == 0].copy().reset_index(drop=True)
    u1_hold = u1_all[u1_all["is_holdout"] == 1].copy().reset_index(drop=True)
    u2_disc = u2_all.copy().reset_index(drop=True)
    u3_disc = u3_all.copy().reset_index(drop=True)

    # Prior R1 (GB200-030 pass 1) exact mask hashes for dedupe
    def r1_mask_hashes(variants, df):
        out = {}
        rdf = df.reset_index(drop=True)
        for v in variants:
            try:
                m = np.asarray(v["mask"](rdf), dtype=bool)
            except Exception:
                continue
            if len(m) == len(rdf) and int(m.sum()) > 0:
                out[np.packbits(m).tobytes()] = v["rule"]
        return out
    r1h1 = r1_mask_hashes(R1.u1_variants(), u1_disc)
    r1h2 = r1_mask_hashes(R1.u2_variants(), u2_disc)
    r1h3 = r1_mask_hashes(R1.u3_variants(), u3_disc)

    # T5 sweep cell hashes
    t5h1, t5n1, t5s1 = load_t5_hashes(u1_disc, "U1")
    t5h2, t5n2, t5s2 = load_t5_hashes(u2_disc, "U2")
    prior_rules = load_prior_rule_strings()

    def dedupe(variants, df, r1h, t5h):
        seen = {}
        kept, dropped = [], []
        for v in variants:
            m = np.asarray(v["mask"](df.reset_index(drop=True)), dtype=bool)
            if len(m) != len(df):
                raise RuntimeError(f"mask length mismatch {v['id']}")
            if int(m.sum()) == 0:
                kept.append(v)
                continue
            key = np.packbits(m).tobytes()
            if key in seen:
                dropped.append((v["id"], v["rule"], "dup_within_pass:" + seen[key]))
                continue
            if key in r1h:
                dropped.append((v["id"], v["rule"], "dup_prior_R1:" + str(r1h[key])))
                continue
            if key in t5h:
                dropped.append((v["id"], v["rule"], "dup_T5_cell:" + str(t5h[key])))
                continue
            if v["rule"].strip().lower() in prior_rules:
                dropped.append((v["id"], v["rule"], "dup_prior_rule_text"))
                continue
            seen[key] = v["id"]
            kept.append(v)
        return kept, dropped

    v1, d1 = dedupe(u1_variants(), u1_disc, r1h1, t5h1)
    v2, d2 = dedupe(u2_variants(), u2_disc, r1h2, t5h2)
    v3, d3 = dedupe(u3_variants(), u3_disc, r1h3, {})
    dropped_all = d1 + d2 + d3

    r1 = evaluate_universe("U1", u1_disc, "price", "game_key", "placed_date", "placed_date", v1, rng)
    r2 = evaluate_universe("U2", u2_disc, "ask", "game", "date", "date", v2, rng, hit_col="outcome_hit")
    r3 = evaluate_universe("U3", u3_disc, "ask", "gid", "date", "date", v3, rng)

    ledger = pd.concat([r1, r2, r3], ignore_index=True)
    evaluated = ledger["n"] > 0
    p = ledger["p_primary"].where(evaluated, np.nan)
    ledger["bh_q"] = np.nan
    ledger.loc[evaluated, "bh_q"] = bh_qvalues(p[evaluated].to_numpy())
    M = int(evaluated.sum())
    ledger["bonf_alpha"] = 0.05 / max(M, 1)
    ledger["bonf_pass"] = (ledger["p_primary"] <= ledger["bonf_alpha"]) & evaluated
    ledger["bh_pass"] = (ledger["bh_q"] <= BH_Q) & evaluated
    ledger["direction"] = np.where(ledger["edge"] > 0, "KEEP",
                                   np.where(ledger["edge"] < 0, "AVOID", "FLAT"))
    ledger["bh_q_univ"] = np.nan
    for uname in ["U1", "U2", "U3"]:
        m = (ledger["universe"] == uname) & evaluated
        if m.sum() > 0:
            ledger.loc[m, "bh_q_univ"] = bh_qvalues(ledger.loc[m, "p_primary"].to_numpy())
    ledger["disc_qualified"] = (
        (ledger["n"] >= 20) & ledger["bh_pass"] &
        (ledger["folds_tested"] >= 2) & (ledger["folds_same_sign"] >= 2)
    )
    ledger["frozen_candidate"] = (ledger["universe"] == "U1") & ledger["disc_qualified"]

    # Freeze U1 qualified and score once on the untouched holdout
    frozen_ids = ledger.loc[ledger["frozen_candidate"], "variant_id"].tolist()
    frozen_variants = [v for v in v1 if v["id"] in frozen_ids]
    hold_df = R1.score_holdout(u1_hold, "price", frozen_variants) if frozen_variants else pd.DataFrame(
        columns=["variant_id", "hold_n", "hold_hit", "hold_ref", "hold_edge", "hold_games", "hold_dates"])
    ledger = ledger.merge(hold_df, on="variant_id", how="left")
    for c in ["hold_n", "hold_hit", "hold_ref", "hold_edge", "hold_games", "hold_dates"]:
        ledger[c] = ledger[c].where(ledger["frozen_candidate"], np.nan)

    verdicts = []
    for _, r in ledger.iterrows():
        if not bool(r["disc_qualified"]):
            v = "NOT CONFIRMED"
        elif r["universe"] in ("U2", "U3"):
            v = "INCONCLUSIVE"
        else:
            hn = r.get("hold_n", np.nan)
            if pd.isna(hn) or hn < 10:
                v = "INCONCLUSIVE"
            else:
                v = "CONFIRMED" if sign(r["hold_edge"]) == sign(r["edge"]) else "NOT CONFIRMED"
        verdicts.append(v)
    ledger["verdict"] = verdicts

    # save
    ledger.to_csv(os.path.join(OUT, "gb200_030_r2_variant_ledger.csv"), index=False)
    pd.DataFrame(dropped_all, columns=["variant_id", "rule", "reason"]).to_csv(
        os.path.join(OUT, "gb200_030_r2_dropped_duplicates.csv"), index=False)
    frozen = dict(study="GB200-030-R2", lane="F_submarkets", sport="NFL",
                  holdout_start=HOLDOUT_START, bh_q=BH_Q,
                  frozen_ids=frozen_ids,
                  frozen_rules=[v["rule"] for v in frozen_variants])
    with open(os.path.join(OUT, "gb200_030_r2_frozen_rules.json"), "w") as f:
        json.dump(frozen, f, indent=1)

    diag = dict(
        study="GB200-030-R2", lane="F_submarkets", sport="NFL", research_only=True,
        holdout_start=HOLDOUT_START, bh_q=BH_Q,
        universes=dict(
            U1=dict(rows_discovery=int(len(u1_disc)), rows_holdout=int(len(u1_hold)),
                    dates=int(u1_disc["placed_date"].nunique()), games=int(u1_disc["game_key"].nunique()),
                    hit=float(u1_disc["hit"].mean()), price=float(u1_disc["price"].mean()),
                    hold_hit=float(u1_hold["hit"].mean()) if len(u1_hold) else None,
                    hold_price=float(u1_hold["price"].mean()) if len(u1_hold) else None,
                    hold_dates=int(u1_hold["placed_date"].nunique()),
                    hold_games=int(u1_hold["game_key"].nunique())),
            U2=dict(rows=int(len(u2_disc)), dates=int(u2_disc["date"].nunique()),
                    games=int(u2_disc["game"].nunique()),
                    hit=float(u2_disc["outcome_hit"].mean()), ask=float(u2_disc["ask"].mean()),
                    date_max=u2_dates_max,
                    schedule_join_missing=int(u2_disc["spread_line"].isna().sum())),
            U3=dict(rows=int(len(u3_disc)), dates=int(u3_disc["date"].nunique()),
                    games=int(u3_disc["gid"].nunique()),
                    hit=float(u3_disc["hit"].mean()), ask=float(u3_disc["ask"].mean()),
                    fair=float(u3_disc["fair"].mean()), date_max=u3_dates_max,
                    price_source="book_contract (NOT real Kalshi ask; supporting only)"),
        ),
        variants=dict(
            defined_by_universe={"U1": len(v1) + len(d1), "U2": len(v2) + len(d2), "U3": len(v3) + len(d3)},
            kept_by_universe={"U1": len(v1), "U2": len(v2), "U3": len(v3)},
            dropped_duplicates=len(dropped_all),
            evaluated=M,
            by_universe=ledger.groupby("universe").size().to_dict(),
            qualified_by_universe={u: int(ledger[(ledger["universe"] == u) & ledger["disc_qualified"]].shape[0]) for u in ["U1", "U2", "U3"]},
            bh_pass_total=int(ledger["bh_pass"].sum()),
            bh_pass_by_universe=ledger[ledger["bh_pass"]].groupby("universe").size().to_dict(),
            bonf_pass_total=int(ledger["bonf_pass"].sum()),
            frozen_u1=int(len(frozen_ids)),
            verdicts=ledger["verdict"].value_counts().to_dict(),
            t5_cells_checked={"U1": [t5n1, t5s1], "U2": [t5n2, t5s2]},
            r1_masks_checked={"U1": len(r1h1), "U2": len(r1h2), "U3": len(r1h3)},
            prior_rule_strings_checked=len(prior_rules),
        ),
    )
    with open(os.path.join(OUT, "gb200_030_r2_summary.json"), "w") as f:
        json.dump(diag, f, indent=1, default=str)

    print(json.dumps(diag, indent=1, default=str))
    cols = ["variant_id", "universe", "rule", "relation", "n", "hit", "ref_mean", "edge",
            "folds_same_sign", "folds_tested", "bh_q", "verdict", "hold_n", "hold_hit", "hold_edge"]
    print("\nTOP QUALIFIED:")
    q = ledger[ledger["disc_qualified"]].sort_values(["universe", "p_primary"])
    print(q[cols].to_string(index=False) if len(q) else "(none)")
    print("\nTOP 25 ALL (n>=20 by p_primary):")
    t = ledger[ledger["n"] >= 20].sort_values("p_primary").head(25)
    print(t[cols].to_string(index=False))


if __name__ == "__main__":
    main()
