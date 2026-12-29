#!/usr/bin/env python3
"""Stage compact NHL / NFL / period-market inputs (read-only source reads)."""
import os, re, glob, json, time
import numpy as np
import pandas as pd
import duckdb

ROOT = "/workspace/master-betting"
OUT = f"{ROOT}/research/game_sim/stage"
TMP = f"{ROOT}/research/game_sim/tmp"
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)

def log(*a):
    print("[stage_other]", *a, flush=True)

def stage_periods():
    d = pd.read_parquet(f"{ROOT}/research/edge_breakthrough_dec16/periods_legs.parquet")
    cols = ["ticker","event","strike","suffix","bid","ask","y","date","sport","period","mtype",
            "gamedate","gid","side","ask_s","bid_s","hit","band"]
    cols = [c for c in cols if c in d.columns]
    nba = d[(d.sport == "NBA") & d.period.isin(["1Q","1H"])].copy()
    nhl = d[(d.sport == "NHL") & d.period.isin(["1P"])].copy()
    nba[cols].to_parquet(f"{OUT}/nba_periods_legs.parquet", index=False)
    nhl[cols].to_parquet(f"{OUT}/nhl_periods_legs.parquet", index=False)
    log("periods nba", nba.shape, nba.period.value_counts().to_dict(), "nhl", nhl.shape, nhl.period.value_counts().to_dict())

def stage_nhl():
    log("NHL panel subset")
    pcols = ["gid","pid","date_et","season","team","opp","home","toi_prior","toi_prior3","toi_trend",
             "pp_toi_prior","pp_toi_prior3","pp_share_prior","pp_share_prior3","pp_share_trend",
             "pp_unit_share_prior","shifts_prior","pos_D","player_rest","n_prior",
             "goal_rate60_prior","goal_rate60_prior3","assist_rate60_prior","assist_rate60_prior3",
             "point_rate60_prior","point_rate60_prior3","sog_rate60_prior","sog_rate60_prior3",
             "goals60_ewm5","assists60_ewm5","points60_ma10","sog60_ma10","iff60_ma10",
             "on_cf_pct_ewm5","shifts_ma10","shifts_ewm5","rest","b2b","three_in_four",
             "backup","goalie_b2b","g_workload","pdo10","sh10","pull_secs","en_gf","en_ga",
             "ppg_for","ppg_against","team_rest_roll","team_gf10","team_ga10","team_sog_f10",
             "team_sog_a10","opp_team_gf10","opp_team_ga10","opp_team_sog_f10","opp_team_sog_a10",
             "opp_backup","opp_goalie_b2b","close_p_ml","close_tot","y_goals","y_assists","y_points","y_sog"]
    p = pd.read_parquet(f"{ROOT}/research/freebuff_runs/fs_nhl_work/panel.parquet", columns=[c for c in pcols])
    p.to_parquet(f"{OUT}/nhl_panel.parquet", index=False)
    log("nhl panel", p.shape, p.season.value_counts().to_dict())

    # team-game goals from panel (3 full seasons) and box_players (2026-27 through Dec 26)
    tg = p.groupby(["gid","date_et","season","team","opp","home"], as_index=False).agg(
        team_goals=("y_goals","sum"), team_sog=("y_sog","sum"), n_skaters=("pid","nunique"))
    opp = tg.rename(columns={"team":"opp","opp":"team","team_goals":"opp_goals","team_sog":"opp_sog"})
    tg = tg.merge(opp[["gid","team","opp_goals","opp_sog"]], on=["gid","team"], how="left")
    tg = tg[(tg.season != "2026-27")].copy()  # 2026-27 from box below
    bp = pd.read_parquet(f"{ROOT}/research/freebuff_runs/fs_nhl_work/box_players.parquet",
                         columns=["gid","slate_date_et","team","opp","home","goals","sog","toi_min","position_group"])
    bp["season"] = "2026-27"
    tg2 = bp.groupby(["gid","slate_date_et","season","team","opp","home"], as_index=False).agg(
        team_goals=("goals","sum"), team_sog=("sog","sum"))
    opp2 = tg2.rename(columns={"team":"opp","opp":"team","team_goals":"opp_goals","team_sog":"opp_sog"})
    tg2 = tg2.merge(opp2[["gid","team","opp_goals","opp_sog"]], on=["gid","team"], how="left")
    tg2 = tg2.rename(columns={"slate_date_et":"date_et"})
    tg = tg[["gid","date_et","season","team","opp","home","team_goals","team_sog","opp_goals","opp_sog"]]
    tg2 = tg2[["gid","date_et","season","team","opp","home","team_goals","team_sog","opp_goals","opp_sog"]]
    team_games = pd.concat([tg, tg2], ignore_index=True).drop_duplicates(["gid","team"])
    team_games["margin"] = team_games["team_goals"] - team_games["opp_goals"]
    team_games.to_parquet(f"{OUT}/nhl_hist_team_games.parquet", index=False)
    log("nhl team games", team_games.shape, team_games.groupby("season").gid.nunique().to_dict())

    # box players / goalies compact
    bp_all = pd.read_parquet(f"{ROOT}/research/freebuff_runs/fs_nhl_work/box_players.parquet")
    bp_all.to_parquet(f"{OUT}/nhl_box_players.parquet", index=False)
    bg = pd.read_parquet(f"{ROOT}/research/freebuff_runs/fs_nhl_work/box_goalies.parquet")
    bg.to_parquet(f"{OUT}/nhl_box_goalies.parquet", index=False)
    log("nhl box", bp_all.shape, bg.shape)

    # goalie game logs 2024-27
    rows = []
    for fn in ["goalie_games_20242025.json","goalie_games_20252026.json","goalie_games_20262027.json"]:
        fp = f"{ROOT}/research/nhl/goalie_features_cache/{fn}"
        if not os.path.exists(fp): continue
        for r in json.load(open(fp)):
            rows.append({k: r.get(k) for k in ["playerId","gameId","gameDate","teamAbbrev","opponentTeamAbbrev",
                                                "homeRoad","goalsAgainst","saves","shotsAgainst","savePct",
                                                "gamesStarted","gamesPlayed","toi","decision"]})
    gd = pd.DataFrame(rows)
    gd.to_parquet(f"{OUT}/nhl_goalie_games.parquet", index=False)
    log("nhl goalie games", gd.shape, gd.gameDate.min() if len(gd) else "", gd.gameDate.max() if len(gd) else "")

    # historical NHL legs (book_contract only; NOT translated_main_fair)
    con = duckdb.connect(); con.execute("SET memory_limit='300MB'; SET threads=1;")
    con.execute(f"SET temp_directory='{TMP}/duck'")
    leg_cols = ["sport","season","date","gid","player_key","market","side","line","alt_dist","ask","fair",
                "hit","price_source","actual","f_mean","f_sd","f_b2b","f_opp_b2b","f_alt_line","f_rest",
                "f_toi","f_pp_toi","f_pp_share","f_shifts","f_rate_prior","f_rate_prior3","f_toi_trend",
                "f_backup","f_close_ml","f_close_tot","f_team_gf10","f_team_ga10","f_opp_team_gf10","f_opp_team_ga10"]
    exist = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{ROOT}/research/runpod_gpu/payload/fs_parlay_legs.parquet')").fetchdf()["column_name"].tolist()
    sel = ",".join([c for c in leg_cols if c in exist])
    con.execute(f"""COPY (SELECT {sel} FROM read_parquet('{ROOT}/research/runpod_gpu/payload/fs_parlay_legs.parquet')
                     WHERE sport='NHL' AND price_source <> 'translated_main_fair')
                    TO '{OUT}/nhl_hist_legs.parquet' (FORMAT PARQUET)""")
    log("nhl hist legs", con.execute(f"SELECT count(*) n FROM read_parquet('{OUT}/nhl_hist_legs.parquet')").fetchdf().iloc[0,0])
    con.close()

def stage_nfl():
    log("NFL clean panel subset")
    keep = ["event_id","market","player","line","gid","pid","date","actual","y","market_p",
            "over_decimal","under_decimal","modal","nfl_season","target_season","target_week",
            "team","position","opponent","home_flag","home_team","away_team","game_id","spread_line",
            "total_line","roof","surface","temp","wind","div_game","home_rest","away_rest","weekday",
            "team_rest","team_spread","team_implied_total","abs_spread","is_favorite","dome",
            "player_rest_days","games_played_prior","yes_bid","yes_ask","no_bid","no_ask",
            "kalshi_spread","ticker","kalshi_event","start_utc","kalshi_series","home",
            "is_qb","is_rb","is_wr","is_te","targets_last","targets_ewm5","targets_ewm10","targets_ma3",
            "carries_last","carries_ewm5","carries_ewm10","carries_ma3","receptions_last",
            "receptions_ewm5","receptions_ewm10","receiving_yards_last","receiving_yards_ewm5",
            "receiving_yards_ewm10","rushing_yards_last","rushing_yards_ewm5","rushing_yards_ewm10",
            "snap_pct_last","snap_pct_ewm5","snap_pct_ewm10","target_share_last","target_share_ewm5",
            "target_share_ewm10","air_yards_share_last","air_yards_share_ewm5","air_yards_share_ewm10",
            "wopr_last","wopr_ewm5","wopr_ewm10","adot_last","adot_ewm5","adot_ewm10",
            "route_participation_last","route_participation_ewm5","route_participation_ewm10",
            "team_pass_rate_ewm5","team_pass_rate_ewm10","team_epa_per_play_ewm5",
            "team_epa_per_play_ewm10","team_pass_epa_per_play_ewm5","team_pass_epa_per_play_ewm10",
            "opp_def_epa_per_play_ewm5","opp_def_pass_epa_per_play_ewm5",
            "th_nfl_team_pace_prior6","th_nfl_opp_pace_prior6","ta_nfl_p_3rd4th_tgt_share",
            "ta_nfl_p_rz_touch_share","th_nfl_lagged_targets_pg","th_nfl_lagged_carries_pg",
            "th_nfl_blowout_prob_proxy","th_nfl_rb1_out_prevg","th_nfl_wr1_out_prevg"]
    cols = pd.read_parquet(f"{ROOT}/research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet",
                           columns=None).columns  # reads metadata? reads full 14MB fine
    # Actually avoid full read twice: read selected directly
    d = pd.read_parquet(f"{ROOT}/research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet",
                        columns=[c for c in keep if c in cols])
    d.to_parquet(f"{OUT}/nfl_clean.parquet", index=False)
    log("nfl clean", d.shape, d.groupby(d.date.dt.strftime("%Y-%m")).size().tail(6).to_dict())

    g = pd.read_csv(f"{ROOT}/data/raw/nfl_games.csv")
    g.to_parquet(f"{OUT}/nfl_games.parquet", index=False)
    log("nfl games", g.shape)

    wcols = ["player_id","player_display_name","position","position_group","season","week","season_type",
             "game_id","team","opponent_team","completions","attempts","passing_yards","passing_tds",
             "interceptions","sacks_suffered","carries","rushing_yards","rushing_tds","targets",
             "receptions","receiving_yards","receiving_tds","receiving_air_yards","target_share",
             "air_yards_share","wopr","fantasy_points_ppr"]
    parts = []
    for yr in [2023, 2024, 2025, 2026]:
        fp = f"{ROOT}/data/raw/nfl_week_{yr}.csv"
        if not os.path.exists(fp):
            continue
        x = pd.read_csv(fp, usecols=lambda c: c in wcols)
        parts.append(x)
    wk = pd.concat(parts, ignore_index=True)
    wk.to_parquet(f"{OUT}/nfl_week.parquet", index=False)
    log("nfl week", wk.shape, wk.groupby("season").size().to_dict())

    # PBP compact: quarter scores + drives (2023-2026)
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=1;")
    con.execute(f"SET temp_directory='{TMP}/duck'")
    qcsv = f"{TMP}/nfl_q.csv"; dcsv = f"{TMP}/nfl_d.csv"
    if os.path.exists(qcsv): os.remove(qcsv)
    if os.path.exists(dcsv): os.remove(dcsv)
    for yr in [2023, 2024, 2025, 2026]:
        fp = f"{ROOT}/research/nfl_specialist/ns9_cos028/raw/play_by_play_{yr}.csv.gz"
        if not os.path.exists(fp):
            continue
        log("PBP processing", yr)
        con.execute(f"""COPY (
            SELECT game_id, CAST(season AS INT) season, CAST(week AS INT) week,
                   any_value(game_date) game_date, any_value(home_team) home_team, any_value(away_team) away_team,
                   CAST(qtr AS INT) qtr, max(total_home_score) home_score_q, max(total_away_score) away_score_q
            FROM read_csv_auto('{fp}', ignore_errors=true)
            WHERE qtr IS NOT NULL AND qtr BETWEEN 1 AND 5
            GROUP BY 1,2,3,7
        ) TO '{TMP}/q_{yr}.csv' (FORMAT CSV, HEADER FALSE)""")
        con.execute(f"""COPY (
            SELECT game_id, CAST(season AS INT) season, CAST(week AS INT) week,
                   any_value(game_date) game_date, any_value(home_team) home_team, any_value(away_team) away_team,
                   posteam, defteam, CAST(drive AS INT) drive,
                   arg_max(fixed_drive_result, CAST(play_id AS DOUBLE)) drive_result,
                   min(CAST(qtr AS INT)) start_qtr,
                   min(score_differential) start_score_diff,
                   count(*) n_plays,
                   sum(pass_attempt) pass_att, sum(rush_attempt) rush_att,
                   sum(yards_gained) yards, sum(epa) epa
            FROM read_csv_auto('{fp}', ignore_errors=true)
            WHERE posteam IS NOT NULL AND drive IS NOT NULL
            GROUP BY 1,2,3,7,8,9,10
        ) TO '{TMP}/d_{yr}.csv' (FORMAT CSV, HEADER FALSE)""")
    qf = sorted(glob.glob(f"{TMP}/q_*.csv"))
    df_ = sorted(glob.glob(f"{TMP}/d_*.csv"))
    if qf:
        qd = pd.concat([pd.read_csv(f, header=None, names=["game_id","season","week","game_date","home_team","away_team","qtr","home_score_q","away_score_q"]) for f in qf], ignore_index=True)
        qd.to_parquet(f"{OUT}/nfl_pbp_quarters.parquet", index=False)
        log("nfl pbp quarters", qd.shape)
    if df_:
        dd = pd.concat([pd.read_csv(f, header=None, names=["game_id","season","week","game_date","home_team","away_team","posteam","defteam","drive","drive_result","start_qtr","start_score_diff","n_plays","pass_att","rush_att","yards","epa"]) for f in df_], ignore_index=True)
        dd.to_parquet(f"{OUT}/nfl_pbp_drives.parquet", index=False)
        log("nfl pbp drives", dd.shape, dd.drive_result.value_counts().head(8).to_dict())
    con.close()
    for f in glob.glob(f"{TMP}/*_*.csv"):
        try: os.remove(f)
        except Exception: pass

if __name__ == "__main__":
    t0 = time.time()
    stage_periods()
    stage_nhl()
    stage_nfl()
    log("done in", round(time.time()-t0, 1), "s")
