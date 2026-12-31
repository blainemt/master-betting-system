#!/usr/bin/env python3
"""Quick exploration for GB200-039 NCAAF G_minutes_rest (read-only)."""
import os, json, re, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
INP = os.path.join(BASE, "inputs")
PRIOR = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R1_ncaaf_F_subm_work", "join_games_038.csv")
SCHED = os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=2026", "part.parquet")


def build_schedule_long(s):
    s = s.copy()
    s["game_id"] = s["game_id"].astype(str)
    s["start_dt"] = pd.to_datetime(s["start_date"], utc=True)
    s["et_date"] = s["start_dt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    s["et_d"] = pd.to_datetime(s["et_date"])
    cols_h = ["game_id", "et_date", "et_d", "home_team", "away_team", "home_points", "away_points", "season_type", "week", "conference_game", "neutral_site", "home_division", "away_division", "home_rank", "away_rank", "fbs_game"]
    h = s[cols_h].copy()
    h["team"] = h["home_team"]; h["opp"] = h["away_team"]; h["team_pts"] = h["home_points"]; h["opp_pts"] = h["away_points"]; h["win"] = (h["home_points"] > h["away_points"]).astype(float); h["is_home"] = True
    a = s[cols_h].copy()
    a["team"] = a["away_team"]; a["opp"] = a["home_team"]; a["team_pts"] = a["away_points"]; a["opp_pts"] = a["home_points"]; a["win"] = (a["away_points"] > a["home_points"]).astype(float); a["is_home"] = False
    keep = ["game_id", "et_date", "et_d", "team", "opp", "team_pts", "opp_pts", "win", "is_home", "season_type", "week", "conference_game", "neutral_site", "home_division", "away_division", "home_rank", "away_rank", "fbs_game"]
    long = pd.concat([h[keep], a[keep]], ignore_index=True).sort_values(["team", "et_d", "game_id"]).reset_index(drop=True)
    long["rest_days"] = (long["et_d"] - long.groupby("team")["et_d"].shift(1)).dt.days
    # prior results strictly before this game (team games earlier date)
    long["margin"] = long["team_pts"] - long["opp_pts"]
    long["prior_n"] = long.groupby("team").cumcount()
    # expand prior stats via groupby rolling on previous rows
    g = long.groupby("team", sort=False)
    long["prior_avg_margin"] = g["margin"].transform(lambda x: x.shift(1).expanding().mean())
    long["prior_win_rate"] = g["win"].transform(lambda x: x.shift(1).astype(float).expanding().mean())
    long["prior_blowout_rate"] = g.apply(lambda d: d["margin"].abs().ge(21).shift(1).expanding().mean()).reset_index(level=0, drop=True)
    long["prior_close_rate"] = g.apply(lambda d: d["margin"].abs().le(7).shift(1).expanding().mean()).reset_index(level=0, drop=True)
    long["prior_avg_total"] = g.apply(lambda d: (d["team_pts"] + d["opp_pts"]).shift(1).expanding().mean()).reset_index(level=0, drop=True)
    # games in prior 4/5 days including current
    dates = long["et_d"].values.astype("datetime64[D]").astype(int)
    long["_dint"] = dates
    def win_count(g, span_days):
        d = g["_dint"].values
        return pd.Series([int(((d >= x - span_days) & (d <= x)).sum()) for x in d], index=g.index)
    long["games_in_4d"] = long.groupby("team").apply(lambda g: win_count(g, 3)).reset_index(level=0, drop=True)
    long["games_in_5d"] = long.groupby("team").apply(lambda g: win_count(g, 4)).reset_index(level=0, drop=True)
    return long


def main():
    s = pd.read_parquet(SCHED)
    s["game_id"] = s["game_id"].astype(str)
    long = build_schedule_long(s)
    # map game_id -> home/away rest/meta
    hmeta = long[long["is_home"]].set_index("game_id")
    ameta = long[~long["is_home"]].set_index("game_id")
    gmeta = pd.DataFrame(index=s["game_id"])
    gmeta["home_rest"] = hmeta["rest_days"]
    gmeta["away_rest"] = ameta["rest_days"]
    gmeta["home_prior_margin"] = hmeta["prior_avg_margin"]
    gmeta["away_prior_margin"] = ameta["prior_avg_margin"]
    gmeta["home_prior_blowout"] = hmeta["prior_blowout_rate"]
    gmeta["away_prior_blowout"] = ameta["prior_blowout_rate"]
    gmeta["home_games_4d"] = hmeta["games_in_4d"]
    gmeta["away_games_4d"] = ameta["games_in_4d"]
    gmeta["home_games_5d"] = hmeta["games_in_5d"]
    gmeta["away_games_5d"] = ameta["games_in_5d"]
    gmeta["sched_et_date"] = hmeta["et_date"]
    gmeta["week_s"] = hmeta["week"]
    gmeta["conf_s"] = hmeta["conference_game"]
    gmeta["neutral_s"] = hmeta["neutral_site"]
    gmeta["home_div"] = hmeta["home_division"]
    gmeta["away_div"] = hmeta["away_division"]
    gmeta["home_pts"] = hmeta["team_pts"]
    gmeta["away_pts"] = ameta["team_pts"]
    gmeta["sched_margin"] = gmeta["home_pts"] - gmeta["away_pts"]
    gmeta["season_type_s"] = hmeta["season_type"]
    gmeta = gmeta.reset_index()

    j = pd.read_csv(PRIOR)
    j["game_id"] = j["game_id"].astype(str)
    k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    d = k[k["sport"] == "NCAAF"].copy()
    d["date"] = d["date"].astype(str)
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
    d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
    d["mid"] = (d["ask"] + d["bid"]) / 2
    d["width"] = d["ask"] - d["bid"]
    d["gamecode"] = d["kalshi_ticker"].str.split("-").str[1].str.replace(r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
    d["legcode"] = d["kalshi_ticker"].str.split("-").str[2]
    d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
    d["line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")
    def pos(row):
        gc = str(row["gamecode"]); tm = str(row["team_tok"])
        if row["stat_family"] == "Total" or not tm or tm == "nan":
            return "na"
        if gc.startswith(tm):
            return "away"
        if gc.endswith(tm):
            return "home"
        return "other"
    d["pos"] = d.apply(pos, axis=1)
    d = d.merge(j[["date", "game", "match_method", "game_id"]], on=["date", "game"], how="left")
    d = d.merge(gmeta, on="game_id", how="left")
    # team-level rest
    d["team_rest"] = np.where(d["pos"] == "home", d["home_rest"], np.where(d["pos"] == "away", d["away_rest"], np.nan))
    d["opp_rest"] = np.where(d["pos"] == "home", d["away_rest"], np.where(d["pos"] == "away", d["home_rest"], np.nan))
    d["rest_adv"] = d["team_rest"] - d["opp_rest"]
    d["game_min_rest"] = d[["home_rest", "away_rest"]].min(axis=1)
    d["game_max_rest"] = d[["home_rest", "away_rest"]].max(axis=1)
    d["team_prior_margin"] = np.where(d["pos"] == "home", d["home_prior_margin"], np.where(d["pos"] == "away", d["away_prior_margin"], np.nan))
    d["opp_prior_margin"] = np.where(d["pos"] == "home", d["away_prior_margin"], np.where(d["pos"] == "away", d["home_prior_margin"], np.nan))
    d["prior_margin_gap"] = d["team_prior_margin"] - d["opp_prior_margin"]

    print("legs", len(d), "matched schedule", d["game_id"].notna().sum(), "rest notna", d["game_min_rest"].notna().sum())
    print("match methods", d["match_method"].value_counts(dropna=False).to_dict())
    print("pos", d["pos"].value_counts().to_dict())
    print("rest value counts (game_min_rest):")
    print(d["game_min_rest"].value_counts().sort_index().to_string())
    print("team_rest value counts:")
    print(d["team_rest"].value_counts().sort_index().to_string())
    print("3in4 max", d[["home_games_4d", "away_games_4d"]].max().to_dict(), "5d max", d[["home_games_5d", "away_games_5d"]].max().to_dict())

    d["cluster"] = d["date"] + "|" + d["game"].astype(str)

    def stats(mask, label, col_price="ask"):
        x = d[mask]
        if len(x) == 0:
            print(f"{label:45s} n=0")
            return
        hit = x["hit"].mean(); ask = x[col_price].mean()
        print(f"{label:45s} n={len(x):5d} hit={hit:.4f} ask={ask:.4f} edge={hit-ask:+.4f} games={x['game'].nunique():4d} dates={x['date'].nunique():2d}")

    print("\n--- Overall / rest categories ---")
    stats(d.index >= 0, "all")
    ce = d["match_method"] == "code_exact"
    stats(ce, "code_exact only")
    for lbl, cond in [
        ("team_rest <=5", d["team_rest"] <= 5),
        ("team_rest ==6", d["team_rest"] == 6),
        ("team_rest ==7", d["team_rest"] == 7),
        ("team_rest 8-11", d["team_rest"].between(8, 11)),
        ("team_rest >=12", d["team_rest"] >= 12),
        ("team_rest first/NaN", d["team_rest"].isna() & (d["pos"] != "na")),
        ("game_min_rest <=5", d["game_min_rest"] <= 5),
        ("game_min_rest <=6", d["game_min_rest"] <= 6),
        ("game_min_rest ==7", d["game_min_rest"] == 7),
        ("game_max_rest >=12", d["game_max_rest"] >= 12),
        ("game_max_rest >=14", d["game_max_rest"] >= 14),
        ("game rest diff |>=3|", (d["home_rest"] - d["away_rest"]).abs() >= 3),
        ("game rest diff |>=7|", (d["home_rest"] - d["away_rest"]).abs() >= 7),
        ("team rest_adv >=3", d["rest_adv"] >= 3),
        ("team rest_adv <=-3", d["rest_adv"] <= -3),
        ("team rest_adv |>=7|", d["rest_adv"].abs() >= 7),
    ]:
        stats(cond, lbl)

    print("\n--- By stat_family x side ---")
    for fam in ["Spread", "Total", "ML"]:
        for side in ["no", "yes"]:
            stats((d["stat_family"] == fam) & (d["side"] == side), f"{fam} {side}")

    print("\n--- Short week / bye by family/side ---")
    for lbl, cond in [
        ("Spread team_rest<=5", (d["stat_family"] == "Spread") & (d["team_rest"] <= 5)),
        ("Spread team_rest<=6", (d["stat_family"] == "Spread") & (d["team_rest"] <= 6)),
        ("Spread team bye>=12", (d["stat_family"] == "Spread") & (d["team_rest"] >= 12)),
        ("Spread side=no team_rest<=6", (d["stat_family"] == "Spread") & (d["side"] == "no") & (d["team_rest"] <= 6)),
        ("Spread side=no team bye>=12", (d["stat_family"] == "Spread") & (d["side"] == "no") & (d["team_rest"] >= 12)),
        ("Spread side=yes team_rest<=6", (d["stat_family"] == "Spread") & (d["side"] == "yes") & (d["team_rest"] <= 6)),
        ("Total game_min<=6", (d["stat_family"] == "Total") & (d["game_min_rest"] <= 6)),
        ("Total game_max>=12", (d["stat_family"] == "Total") & (d["game_max_rest"] >= 12)),
        ("Total side=no game_min<=6", (d["stat_family"] == "Total") & (d["side"] == "no") & (d["game_min_rest"] <= 6)),
        ("Total side=yes game_max>=12", (d["stat_family"] == "Total") & (d["side"] == "yes") & (d["game_max_rest"] >= 12)),
    ]:
        stats(cond, lbl)

    print("\n--- Expected blowout proxies / prior stats ---")
    for lbl, cond in [
        ("spread line >=14", (d["stat_family"] == "Spread") & (d["line"] >= 14)),
        ("spread line >=21", (d["stat_family"] == "Spread") & (d["line"] >= 21)),
        ("spread line <=7 side=no", (d["stat_family"] == "Spread") & (d["line"] <= 7) & (d["side"] == "no")),
        ("spread line <=7 side=yes", (d["stat_family"] == "Spread") & (d["line"] <= 7) & (d["side"] == "yes")),
        ("Spread prior_gap>=14 side=no", (d["stat_family"] == "Spread") & (d["prior_margin_gap"] >= 14) & (d["side"] == "no")),
        ("Spread prior_gap>=14 side=yes", (d["stat_family"] == "Spread") & (d["prior_margin_gap"] >= 14) & (d["side"] == "yes")),
        ("Spread team prior blowout>=0.5", (d["stat_family"] == "Spread") & (d["team_prior_blowout"] >= 0.5) if "team_prior_blowout" in d else d.index < 0),
        ("FBS-FCS game", d["home_div"].eq("fbs") & d["away_div"].ne("fbs") | d["home_div"].ne("fbs") & d["away_div"].eq("fbs")),
        ("FBS-FBS game", d["home_div"].eq("fbs") & d["away_div"].eq("fbs")),
        ("FCS-FCS game", d["home_div"].eq("fcs") & d["away_div"].eq("fcs")),
        ("conference game", d["conf_s"] == True),
        ("neutral site", d["neutral_s"] == True),
        ("actual blowout>=21", d["sched_margin"].abs() >= 21),
        ("actual one-score<=7", d["sched_margin"].abs() <= 7),
    ]:
        stats(cond, lbl)

    print("\n--- actual blowout conditional hit (diagnostic, post-hoc) ---")
    for lbl, cond in [
        ("Spread yes line>=14 actual blowout", (d["stat_family"] == "Spread") & (d["side"] == "yes") & (d["line"] >= 14) & (d["sched_margin"].abs() >= 21)),
        ("Spread no line>=14 actual blowout", (d["stat_family"] == "Spread") & (d["side"] == "no") & (d["line"] >= 14) & (d["sched_margin"].abs() >= 21)),
        ("Total side=no actual blowout", (d["stat_family"] == "Total") & (d["side"] == "no") & (d["sched_margin"].abs() >= 21)),
        ("Total side=yes actual blowout", (d["stat_family"] == "Total") & (d["side"] == "yes") & (d["sched_margin"].abs() >= 21)),
    ]:
        stats(cond, lbl)

if __name__ == "__main__":
    main()
