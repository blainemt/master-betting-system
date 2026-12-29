#!/usr/bin/env python3
import os, glob, time
import pandas as pd, duckdb
ROOT="/workspace/master-betting"; OUT=f"{ROOT}/research/game_sim/stage"; TMP=f"{ROOT}/research/game_sim/tmp"
os.makedirs(TMP, exist_ok=True)
def log(*a): print("[stage_nfl_pbp]", *a, flush=True)
con=duckdb.connect(); con.execute("SET memory_limit='500MB'; SET threads=1;")
con.execute(f"SET temp_directory='{TMP}/duck'")
for f in glob.glob(f"{TMP}/q_*.csv")+glob.glob(f"{TMP}/d_*.csv"):
    os.remove(f)
for yr in [2023,2024,2025,2026]:
    fp=f"{ROOT}/research/nfl_specialist/ns9_cos028/raw/play_by_play_{yr}.csv.gz"
    if not os.path.exists(fp): continue
    t0=time.time(); log("PBP", yr)
    con.execute(f"""COPY (
        SELECT game_id, CAST(season AS INT) AS season, CAST(week AS INT) AS wk,
               any_value(game_date) AS game_date, any_value(home_team) AS home_team, any_value(away_team) AS away_team,
               CAST(qtr AS INT) AS qtr, max(total_home_score) AS home_score_q, max(total_away_score) AS away_score_q
        FROM read_csv_auto('{fp}', ignore_errors=true)
        WHERE qtr IS NOT NULL AND qtr BETWEEN 1 AND 5
        GROUP BY 1,2,3,7
    ) TO '{TMP}/q_{yr}.csv' (FORMAT CSV, HEADER FALSE)""")
    con.execute(f"""COPY (
        SELECT game_id, CAST(season AS INT) AS season, CAST(week AS INT) AS wk,
               any_value(game_date) AS game_date, any_value(home_team) AS home_team, any_value(away_team) AS away_team,
               posteam, defteam, CAST(drive AS INT) AS drive,
               arg_max(fixed_drive_result, CAST(play_id AS DOUBLE)) AS drive_result,
               min(CAST(qtr AS INT)) AS start_qtr,
               min(score_differential) AS start_score_diff,
               count(*) AS n_plays,
               sum(pass_attempt) AS pass_att, sum(rush_attempt) AS rush_att,
               sum(yards_gained) AS yards, sum(epa) AS epa
        FROM read_csv_auto('{fp}', ignore_errors=true)
        WHERE posteam IS NOT NULL AND drive IS NOT NULL
        GROUP BY 1,2,3,7,8,9
    ) TO '{TMP}/d_{yr}.csv' (FORMAT CSV, HEADER FALSE)""")
    log("done", yr, round(time.time()-t0,1))
qf=sorted(glob.glob(f"{TMP}/q_*.csv")); df_=sorted(glob.glob(f"{TMP}/d_*.csv"))
if qf:
    qd=pd.concat([pd.read_csv(f,header=None,names=["game_id","season","week","game_date","home_team","away_team","qtr","home_score_q","away_score_q"]) for f in qf],ignore_index=True)
    qd.to_parquet(f"{OUT}/nfl_pbp_quarters.parquet",index=False); log("quarters",qd.shape)
if df_:
    dd=pd.concat([pd.read_csv(f,header=None,names=["game_id","season","week","game_date","home_team","away_team","posteam","defteam","drive","drive_result","start_qtr","start_score_diff","n_plays","pass_att","rush_att","yards","epa"]) for f in df_],ignore_index=True)
    dd.to_parquet(f"{OUT}/nfl_pbp_drives.parquet",index=False); log("drives",dd.shape,dd.drive_result.value_counts().head(8).to_dict())
for f in qf+df_:
    try: os.remove(f)
    except Exception: pass
con.close()
