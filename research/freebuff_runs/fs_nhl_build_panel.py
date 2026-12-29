#!/usr/bin/env python3
"""FS-NHL helper: build compact multi-season panel, contract lines, box lookup.

Reads verified derived inputs only:
  research/freebuff_runs/ext007_work/nhl_feat.parquet
  research/freebuff_runs/ext007_work/nhl_outcomes.parquet
  data/projection_cache/nhl_contracts.pkl
  data/raw/nhl_box/*.json
  data/real_bets/*nhl*legs.json
Writes compact parquet/json only to research/freebuff_runs/fs_nhl_work/.
ET slate dates use America/New_York conversion of UTC timestamps.
"""
from __future__ import annotations

import glob
import json
import os
import re
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fs_nhl_work")
os.makedirs(WORK, exist_ok=True)
ET = ZoneInfo("America/New_York")

FEATURES = [
    "toi_prior", "toi_prior3", "toi_trend", "pp_toi_prior", "pp_toi_prior3",
    "pp_share_prior", "pp_share_prior3", "pp_share_trend", "pp_unit_share_prior",
    "shifts_prior", "pos_D", "player_rest", "n_prior",
    "goal_rate60_prior", "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
    "point_rate60_prior", "point_rate60_prior3", "sog_rate60_prior", "sog_rate60_prior3",
    "adv_toi5", "adv_toi10", "adv_pp_toi10", "adv_pp_share5", "adv_pp_share10",
    "pp_toi_ma10", "pp_share_v_ma10", "goals60_ewm5", "assists60_ewm5",
    "points60_ma10", "sog60_ma10", "icf60_ma10", "iff60_ma10",
    "on_cf_pct_ewm5", "shifts_ma10", "shifts_ewm5",
    "rest", "b2b", "three_in_four", "tz_shift", "east_shift", "travel_km",
    "trip_idx", "homecoming", "backup", "goalie_b2b", "g_workload",
    "pdo10", "sh10", "shot_minus_goal", "comeback", "pull_secs", "en_gf", "en_ga",
    "ppg_for", "ppg_against", "pens_drawn", "block_rate", "hits", "fo_pct",
    "bottom_share", "divisional", "team_rest_roll", "team_gf10", "team_ga10",
    "team_sog_f10", "team_sog_a10",
    "opp_rest", "opp_b2b", "opp_three_in_four", "opp_tz_shift", "opp_east_shift",
    "opp_travel_km", "opp_trip_idx", "opp_homecoming", "opp_backup", "opp_goalie_b2b",
    "opp_g_workload", "opp_pdo10", "opp_sh10", "opp_shot_minus_goal", "opp_comeback",
    "opp_pull_secs", "opp_en_gf", "opp_en_ga", "opp_ppg_for", "opp_ppg_against",
    "opp_pens_drawn", "opp_block_rate", "opp_hits", "opp_fo_pct", "opp_bottom_share",
    "opp_divisional", "opp_team_gf10", "opp_team_ga10", "opp_team_sog_f10", "opp_team_sog_a10",
    "close_p_ml", "close_tot",
]
OUTCOMES = ["y_goals", "y_assists", "y_points", "y_sog", "cur_toi", "cur_pp_toi", "cur_shifts"]


def parse_toi(x):
    if isinstance(x, (int, float)):
        return float(x)
    if not x or not isinstance(x, str):
        return np.nan
    m = re.match(r"^(\d+):(\d+)$", x.strip())
    if not m:
        return np.nan
    return int(m.group(1)) + int(m.group(2)) / 60.0


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_parts(full):
    toks = norm_name(full).split()
    if not toks:
        return "", ""
    # drop suffix like jr/sr/ii
    while len(toks) > 1 and toks[-1] in ("jr", "sr", "ii", "iii", "iv"):
        toks = toks[:-1]
    return toks[0][:1], toks[-1]


def parse_box():
    rows = []
    goalies = []
    mismatches = 0
    files = sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")))
    for f in files:
        d = json.load(open(f))
        gid = str(d.get("id"))
        st = d.get("startTimeUTC")
        if st:
            et_date = pd.Timestamp(st).tz_convert(ET).strftime("%Y-%m-%d")
        else:
            et_date = str(d.get("gameDate"))
        if str(d.get("gameDate")) and str(d.get("gameDate")) != et_date:
            mismatches += 1
        teams = {
            "awayTeam": d["awayTeam"]["abbrev"],
            "homeTeam": d["homeTeam"]["abbrev"],
        }
        for side, team in teams.items():
            opp = teams["homeTeam"] if side == "awayTeam" else teams["awayTeam"]
            home = 1 if side == "homeTeam" else 0
            pgs = d["playerByGameStats"][side]
            for pos_group in ("forwards", "defense"):
                for p in pgs.get(pos_group, []):
                    nm = p.get("name", {}).get("default", "")
                    fi, ln = name_parts(nm)
                    rows.append({
                        "gid": gid, "slate_date_et": et_date, "team": team, "opp": opp,
                        "home": home, "pid": str(p.get("playerId")), "name_box": nm,
                        "first_initial": fi, "last_name": ln, "position": p.get("position"),
                        "position_group": pos_group,
                        "goals": p.get("goals"), "assists": p.get("assists"),
                        "points": p.get("points"), "sog": p.get("sog"),
                        "toi_min": parse_toi(p.get("toi")), "shifts": p.get("shifts"),
                        "pp_goals": p.get("powerPlayGoals"),
                    })
            # goalie starter
            gs = pgs.get("goalies", [])
            if gs:
                starters = [g for g in gs if g.get("starter")]
                if not starters:
                    starters = sorted(gs, key=lambda g: parse_toi(g.get("toi")) or 0, reverse=True)[:1]
                g = starters[0]
                goalies.append({
                    "gid": gid, "slate_date_et": et_date, "team": team, "opp": opp,
                    "home": home, "starter_pid": str(g.get("playerId")),
                    "starter_name": g.get("name", {}).get("default", ""),
                    "shots_against": g.get("shotsAgainst"), "saves": g.get("saves"),
                    "goals_against": g.get("goalsAgainst"),
                    "toi_min": parse_toi(g.get("toi")),
                })
    return pd.DataFrame(rows), pd.DataFrame(goalies), {"box_files": len(files), "date_mismatches": mismatches}


def main():
    fb = pd.read_parquet(os.path.join(HERE, "ext007_work", "nhl_feat.parquet"))
    ob = pd.read_parquet(os.path.join(HERE, "ext007_work", "nhl_outcomes.parquet"))
    keep_feat = ["gid", "pid", "date_et", "season", "team", "opp", "home"] + [c for c in FEATURES if c in fb.columns]
    # keep source r2/box meta; home already in fb; date_et
    p = fb[keep_feat].copy()
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p = p.merge(
        ob[["gid", "pid", "y_goals", "y_assists", "y_points", "y_sog",
            "cur_toi", "cur_pp_toi", "cur_shifts"]].assign(gid=lambda x: x["gid"].astype(str), pid=lambda x: x["pid"].astype(str)),
        on=["gid", "pid"], how="left", validate="one_to_one",
    )
    p["date_et"] = pd.to_datetime(p["date_et"]).dt.strftime("%Y-%m-%d")
    p = p.sort_values(["date_et", "gid", "pid"]).reset_index(drop=True)

    # --- fill missing prior features for 2026-27 dates 2026-12-16..22 from strictly prior outcomes ---
    fill_counts = {}
    p["_ord"] = pd.to_datetime(p["date_et"]).astype("int64") // 10**9 // 86400
    # player rolling from outcomes
    p = p.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    g = p.groupby("pid", sort=False)
    cnt_prior = g.cumcount()
    cum_toi = g["cur_toi"].cumsum() - p["cur_toi"]
    prev_cnt = cnt_prior.replace(0, np.nan)
    toi_prior_c = cum_toi / prev_cnt
    toi_prior3_c = g["cur_toi"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    shifts_prior_c = (g["cur_shifts"].cumsum() - p["cur_shifts"]) / prev_cnt
    cum_g = g["y_goals"].cumsum() - p["y_goals"]
    cum_a = g["y_assists"].cumsum() - p["y_assists"]
    cum_pt = g["y_points"].cumsum() - p["y_points"]
    cum_sog = g["y_sog"].cumsum() - p["y_sog"]
    # prior 3 rolling rates
    def roll3_rate(val, toi):
        prev_val = val.groupby(p["pid"]).shift(1)
        prev_toi = toi.groupby(p["pid"]).shift(1)
        rv = prev_val.groupby(p["pid"]).rolling(3, min_periods=1).sum().reset_index(level=0, drop=True)
        rt = prev_toi.groupby(p["pid"]).rolling(3, min_periods=1).sum().reset_index(level=0, drop=True)
        return 60.0 * rv / rt.replace(0, np.nan)
    pt_prior3_c = roll3_rate(p["y_points"], p["cur_toi"])
    ga_prior3_c = roll3_rate(p["y_goals"], p["cur_toi"])
    as_prior3_c = roll3_rate(p["y_assists"], p["cur_toi"])
    so_prior3_c = roll3_rate(p["y_sog"], p["cur_toi"])
    calc = {
        "n_prior": cnt_prior,
        "toi_prior": toi_prior_c,
        "toi_prior3": toi_prior3_c,
        "shifts_prior": shifts_prior_c,
        "goal_rate60_prior": 60.0 * cum_g / cum_toi.replace(0, np.nan),
        "assist_rate60_prior": 60.0 * cum_a / cum_toi.replace(0, np.nan),
        "point_rate60_prior": 60.0 * cum_pt / cum_toi.replace(0, np.nan),
        "sog_rate60_prior": 60.0 * cum_sog / cum_toi.replace(0, np.nan),
        "goal_rate60_prior3": ga_prior3_c,
        "assist_rate60_prior3": as_prior3_c,
        "point_rate60_prior3": pt_prior3_c,
        "sog_rate60_prior3": so_prior3_c,
    }
    # carry-forward strictly prior for pp / usage columns that box cannot supply
    carry_cols = [
        "pp_toi_prior", "pp_toi_prior3", "pp_share_prior", "pp_share_prior3",
        "pp_share_trend", "pp_unit_share_prior", "pp_toi_ma10", "pp_share_v_ma10",
        "adv_pp_toi10", "adv_pp_share5", "adv_pp_share10", "pos_D",
    ]
    p = p.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    for c in carry_cols:
        if c in p.columns:
            c2 = p.groupby("pid")[c].ffill()
            m = p[c].isna() & c2.notna()
            calc[c] = c2
            if m.any():
                p.loc[m, c] = c2[m]
                fill_counts[c] = int(m.sum())
    for c, v in calc.items():
        if c not in p.columns:
            continue
        v = pd.Series(v, index=p.index)
        m = p[c].isna() & v.notna()
        if m.any():
            p.loc[m, c] = v[m]
            fill_counts[c] = fill_counts.get(c, 0) + int(m.sum())
    # player rest
    p["_d"] = pd.to_datetime(p["date_et"])
    prev_d = p.groupby("pid")["_d"].shift(1)
    pr = (p["_d"] - prev_d).dt.days
    m = p["player_rest"].isna() & pr.notna()
    if m.any():
        p.loc[m, "player_rest"] = pr[m]
        fill_counts["player_rest"] = int(m.sum())

    # team-game table from outcomes for rolling team stats and rest
    tg = p.groupby(["gid", "date_et", "team", "opp"], as_index=False).agg(
        gf=("y_goals", "sum"), sog_f=("y_sog", "sum"))
    # opponent stats per gid/team
    opp_map = p[["gid", "team", "opp"]].drop_duplicates()
    opp_stats = tg[["gid", "team", "gf", "sog_f"]].rename(
        columns={"team": "opp", "gf": "ga", "sog_f": "sog_a"})
    tg = tg.merge(opp_stats, on=["gid", "opp"], how="left")
    tg["_d"] = pd.to_datetime(tg["date_et"])
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    gtg = tg.groupby("team", sort=False)
    for c in ["gf", "ga", "sog_f", "sog_a"]:
        tg[c + "_10"] = gtg[c].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    tg["_prev_d"] = gtg["_d"].shift(1)
    tg["rest_calc"] = (tg["_d"] - tg["_prev_d"]).dt.days
    tg["b2b_calc"] = (tg["rest_calc"] == 1).astype(float)
    tg.loc[tg["rest_calc"].isna(), "b2b_calc"] = np.nan
    # 3-in-4: count of team games in [d-3, d] inclusive >=3
    tg["three_in_four_calc"] = np.nan
    for team, idx in tg.groupby("team").groups.items():
        sub = tg.loc[idx, ["_d"]].reset_index()
        dates = sub["_d"].values.astype("datetime64[D]")
        vals = []
        for i, dtv in enumerate(dates):
            lo = dtv - np.timedelta64(3, "D")
            vals.append(float(((dates[: i + 1] >= lo) & (dates[: i + 1] <= dtv)).sum() >= 3))
        for j, orig_i in enumerate(sub["index"].values):
            tg.loc[orig_i, "three_in_four_calc"] = vals[j]
    tmap = tg[["gid", "team", "gf_10", "ga_10", "sog_f_10", "sog_a_10",
               "rest_calc", "b2b_calc", "three_in_four_calc"]]
    p = p.merge(tmap, on=["gid", "team"], how="left", suffixes=("", "_tg"))
    # opp map
    topp = tmap.rename(columns={"team": "opp", "gf_10": "o_gf_10", "ga_10": "o_ga_10",
                                "sog_f_10": "o_sog_f_10", "sog_a_10": "o_sog_a_10",
                                "rest_calc": "o_rest_calc", "b2b_calc": "o_b2b_calc",
                                "three_in_four_calc": "o_three_in_four_calc"})
    p = p.merge(topp, on=["gid", "opp"], how="left")
    fills = {
        "team_gf10": "gf_10", "team_ga10": "ga_10", "team_sog_f10": "sog_f_10",
        "team_sog_a10": "sog_a_10", "opp_team_gf10": "o_gf_10", "opp_team_ga10": "o_ga_10",
        "opp_team_sog_f10": "o_sog_f_10", "opp_team_sog_a10": "o_sog_a_10",
        "rest": "rest_calc", "b2b": "b2b_calc", "three_in_four": "three_in_four_calc",
        "opp_rest": "o_rest_calc", "opp_b2b": "o_b2b_calc", "opp_three_in_four": "o_three_in_four_calc",
    }
    for dst, src in fills.items():
        if dst in p.columns and src in p.columns:
            m = p[dst].isna() & p[src].notna()
            if m.any():
                p.loc[m, dst] = p.loc[m, src]
                fill_counts[dst] = fill_counts.get(dst, 0) + int(m.sum())
    if "toi_trend" in p.columns:
        m = p["toi_trend"].isna() & p["toi_prior"].notna() & p["toi_prior3"].notna()
        if m.any():
            p.loc[m, "toi_trend"] = p.loc[m, "toi_prior"] - p.loc[m, "toi_prior3"]
            fill_counts["toi_trend"] = int(m.sum())
    p = p.drop(columns=[c for c in ["gf_10", "ga_10", "sog_f_10", "sog_a_10", "rest_calc", "b2b_calc",
                                    "three_in_four_calc", "o_gf_10", "o_ga_10", "o_sog_f_10", "o_sog_a_10",
                                    "o_rest_calc", "o_b2b_calc", "o_three_in_four_calc", "_ord", "_d"]
                         if c in p.columns])

    # box lookup + goalie-derived features
    bx, bg, box_meta = parse_box()
    bx.to_parquet(os.path.join(WORK, "box_players.parquet"), index=False)
    bg.to_parquet(os.path.join(WORK, "box_goalies.parquet"), index=False)
    # goalie features for 2026-27 team-games
    bg["_d"] = pd.to_datetime(bg["slate_date_et"])
    bg = bg.sort_values(["team", "slate_date_et", "gid"]).reset_index(drop=True)
    gb = bg.groupby("team", sort=False)
    bg["prev_date"] = gb["_d"].shift(1)
    bg["rest_g"] = (bg["_d"] - bg["prev_date"]).dt.days
    bg["prev_starter"] = gb["starter_pid"].shift(1)
    bg["goalie_b2b_c"] = ((bg["rest_g"] == 1) & (bg["starter_pid"] == bg["prev_starter"])).astype(float)
    bg.loc[bg["rest_g"].isna(), "goalie_b2b_c"] = np.nan
    bg["team_gp_prior"] = gb.cumcount()
    # prior starter counts per team
    starts_by_team = bg.groupby(["team", "starter_pid"]).size()
    # cumulative prior starts share for target starter: compute via expanding per team/starter
    bg["start_flag"] = 1.0
    cnt_prior_t = bg.groupby("team").cumcount()
    starter_prior = []
    team_prior_counts = {}
    # count of previous starts by this starter per team
    seen = {}
    for i, row in bg.iterrows():
        key = (row["team"], row["starter_pid"])
        pr = seen.get(key, 0)
        tp = row["team_gp_prior"]
        if tp >= 5:
            share = pr / tp
            b = 1.0 if share < 0.40 else 0.0
        else:
            b = np.nan
        starter_prior.append(b)
        seen[key] = pr + 1
    bg["backup_c"] = starter_prior
    # g_workload: shots faced by starter in prior 8 days excluding current
    gw = []
    for i, row in bg.iterrows():
        sub = bg[(bg["team"] == row["team"]) & (bg["_d"] < row["_d"]) &
                 (bg["_d"] >= row["_d"] - pd.Timedelta(days=7)) &
                 (bg["starter_pid"] == row["starter_pid"])]
        gw.append(float(sub["shots_against"].fillna(0).sum()))
    bg["g_workload_c"] = gw
    gf_team = bg[["gid", "team", "goalie_b2b_c", "backup_c", "g_workload_c"]]
    gf_opp = gf_team.rename(columns={"team": "opp", "goalie_b2b_c": "opp_goalie_b2b_c",
                                     "backup_c": "opp_backup_c", "g_workload_c": "opp_g_workload_c"})
    p = p.merge(gf_team, on=["gid", "team"], how="left").merge(gf_opp, on=["gid", "opp"], how="left")
    for dst, src in [("goalie_b2b", "goalie_b2b_c"), ("backup", "backup_c"), ("g_workload", "g_workload_c"),
                     ("opp_goalie_b2b", "opp_goalie_b2b_c"), ("opp_backup", "opp_backup_c"),
                     ("opp_g_workload", "opp_g_workload_c")]:
        if dst in p.columns and src in p.columns:
            m = p[dst].isna() & p[src].notna()
            if m.any():
                p.loc[m, dst] = p.loc[m, src]
                fill_counts[dst] = fill_counts.get(dst, 0) + int(m.sum())
    p = p.drop(columns=[c for c in ["goalie_b2b_c", "backup_c", "g_workload_c", "opp_goalie_b2b_c",
                                    "opp_backup_c", "opp_g_workload_c"] if c in p.columns])

    # contract lines from nhl_contracts
    c = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_contracts.pkl"))
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["season"] = c["gid"].str[:4].map({"2023": "2023-24", "2024": "2024-25", "2025": "2025-26", "2026": "2026-27"})
    c["fair_yes"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["fair_no"] = 1.0 - c["fair_yes"]
    c["ask_yes"] = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce")
    c["ask_no"] = 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce")
    c["y_over"] = pd.to_numeric(c["y"], errors="coerce")
    c["y_no"] = 1.0 - c["y_over"]
    c["slate_date_et"] = pd.to_datetime(c["date"]).dt.strftime("%Y-%m-%d")
    c = c[[
        "event_id", "market", "player", "line", "gid", "pid", "date", "slate_date_et", "season",
        "actual", "y_over", "y_no", "books", "fair_yes", "fair_no", "ask_yes", "ask_no",
        "over_decimal", "under_decimal", "actual_book", "modal",
    ]].copy()
    # feature join match
    joint = c.merge(p[["gid", "pid", "team", "opp", "home", "toi_prior"]], on=["gid", "pid"], how="left")
    c.to_parquet(os.path.join(WORK, "contracts_lines.parquet"), index=False)
    contract_cov = {
        "rows": int(len(c)),
        "matched_panel": int(joint["toi_prior"].notna().sum()),
        "unmatched_panel": int(joint["toi_prior"].isna().sum()),
        "by_season_market": {f"{k[0]}|{k[1]}": int(v) for k, v in c.groupby(["season", "market"]).size().items()},
        "by_season_line": {f"{k[0]}|{k[1]}|{k[2]}": int(v) for k, v in c.groupby(["season", "market", "line"]).size().items()},
        "books_ge2": int((c["books"] >= 2).sum()),
        "modal": float(pd.to_numeric(c["modal"], errors="coerce").mean()),
    }

    # real_bets NHL legs compact
    leg_rows = []
    all_leg_files = sorted(glob.glob(os.path.join(ROOT, "data", "real_bets", "*.json")))
    for f in all_leg_files:
        if "nhl" not in os.path.basename(f).lower():
            continue
        d = json.load(open(f))
        legs = d["legs"] if isinstance(d, dict) and "legs" in d else d
        if not isinstance(legs, list):
            continue
        for x in legs:
            if not isinstance(x, dict):
                continue
            tick = str(x.get("ticker", ""))
            if not (tick.startswith("KXNHLPTS") or tick.startswith("KXNHLGOAL")):
                continue
            player = x.get("player") or x.get("who")
            team = x.get("team") or ""
            if not isinstance(team, str) or team in ("", "None"):
                mt = re.search(r"-\d{2}[A-Z]{3}\d{2}[A-Z]+-([A-Z]{3})", tick)
                team = mt.group(1) if mt else ""
            line = x.get("line")
            if line in (None, "None"):
                lm0 = re.search(r"-(\d+)$", tick)
                line = float(int(lm0.group(1)) - 0.5) if lm0 else np.nan
            if "KXNHLGOAL" in tick:
                market = "player_goals"
                yes_ask = pd.to_numeric(x.get("yes_ask"), errors="coerce")
                side = str(x.get("side", "no")).lower()
                ask = pd.to_numeric(x.get("ask", x.get("side_ask", x.get("market_ask"))), errors="coerce")
                model_p = pd.to_numeric(x.get("model", x.get("model_p", x.get("cal_p"))), errors="coerce")
                model_side = 1.0 - model_p if side == "no" else model_p
            else:
                market = x.get("market", "player_points")
                try:
                    line = float(line)
                except Exception:
                    pass
                side = str(x.get("side", "no")).lower()
                ask = pd.to_numeric(x.get("ask_now", x.get("price", x.get("market_ask", x.get("ask", x.get("side_ask"))))), errors="coerce")
                yes_ask = pd.to_numeric(x.get("yes_ask"), errors="coerce")
                model_side = pd.to_numeric(x.get("p", x.get("model_p", x.get("cal_p"))), errors="coerce")
            st = x.get("start_utc")
            if st:
                dt_et = pd.Timestamp(st).tz_convert(ET)
                date_et = dt_et.strftime("%Y-%m-%d")
            else:
                # fall back to ticker date token e.g. 26NOV28
                mdt = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", tick)
                if mdt:
                    mon = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}[mdt.group(2)]
                    date_et = f"20{mdt.group(1)}-{mon:02d}-{int(mdt.group(3)):02d}"
                else:
                    date_et = None
            leg_rows.append({
                "source_file": os.path.basename(f), "ticker": tick, "market": market,
                "player": player, "team": team, "line": line, "side": side, "ask": ask,
                "yes_ask": yes_ask, "model_p_side": model_side, "date_et": date_et,
                "game": x.get("game"), "desc": x.get("desc") or x.get("leg"),
            })
    rb = pd.DataFrame(leg_rows)
    if len(rb):
        rb["has_ask"] = rb["ask"].notna()
        rb["has_model"] = rb["model_p_side"].notna()
        rb = rb.sort_values(["ticker", "side", "has_ask", "has_model"], ascending=[True, True, False, False])
        rb = rb.drop_duplicates(["ticker", "side"], keep="first").drop(columns=["has_ask", "has_model"])
    # attach player match keys
    rb["first_initial"] = rb["player"].map(lambda s: name_parts(s)[0])
    rb["last_name"] = rb["player"].map(lambda s: name_parts(s)[1])
    rb.to_parquet(os.path.join(WORK, "real_bets_nhl.parquet"), index=False)

    # save panel (selected)
    p["season"] = p["season"].astype(str)
    p.to_parquet(os.path.join(WORK, "panel.parquet"), index=False)

    cov = {
        "panel_rows": int(len(p)),
        "panel_cols": int(len(p.columns)),
        "panel_games": int(p["gid"].nunique()),
        "panel_by_season": {
            s: {
                "rows": int(len(p[p["season"] == s])),
                "games": int(p[p["season"] == s]["gid"].nunique()),
                "dates": int(p[p["season"] == s]["date_et"].nunique()),
                "date_min": str(p[p["season"] == s]["date_et"].min()),
                "date_max": str(p[p["season"] == s]["date_et"].max()),
            } for s in sorted(p["season"].unique())
        },
        "feature_missing_2026_27": {
            c: round(float(p.loc[p["season"] == "2026-27", c].isna().mean()), 4)
            for c in FEATURES if c in p.columns
        },
        "feature_missing_2023_24": {
            c: round(float(p.loc[p["season"] == "2023-24", c].isna().mean()), 4)
            for c in FEATURES if c in p.columns
        },
        "fill_counts": fill_counts,
        "box_meta": box_meta,
        "contracts": contract_cov,
        "real_bets_rows": int(len(rb)),
        "real_bets_by_file": {k: int(v) for k, v in rb["source_file"].value_counts().items()},
    }
    with open(os.path.join(WORK, "panel_coverage.json"), "w") as fh:
        json.dump(cov, fh, indent=2)
    print(json.dumps({k: v for k, v in cov.items() if k not in ("feature_missing_2026_27", "feature_missing_2023_24")}, indent=2))


if __name__ == "__main__":
    main()
