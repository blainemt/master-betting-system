#!/usr/bin/env python3
"""FBQ-791 local lightweight prep: NCAAB game-level table + closing totals."""
import json, math
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/fbq791_work"
NCAAB = ROOT / "research/freebuff_runs/fs_ncaab_features.parquet"
LEGS = ROOT / "research/freebuff_runs/fs_parlay_legs.parquet"

def main():
    con = duckdb.connect()
    f = con.execute(f"""
      SELECT CAST(game_id AS VARCHAR) gid, CAST(season AS VARCHAR) season,
             CAST(start_utc AS TIMESTAMPTZ) start_utc,
             CAST(home_abbr AS VARCHAR) home_abbr, CAST(away_abbr AS VARCHAR) away_abbr,
             CAST(home_score AS DOUBLE) home_score, CAST(away_score AS DOUBLE) away_score,
             CAST(total_points AS DOUBLE) actual_total, CAST(tempo AS DOUBLE) actual_pace,
             final, state
      FROM read_parquet('{NCAAB}')
      WHERE final = TRUE AND total_points IS NOT NULL AND start_utc IS NOT NULL
    """).df()
    # closing total line from fs_parlay_legs
    cl = con.execute(f"""
      SELECT CAST(gid AS VARCHAR) gid, ANY_VALUE(CAST(date AS VARCHAR)) date,
             median(CAST(line AS DOUBLE)) close_line,
             count(*) n_rows
      FROM read_parquet('{LEGS}')
      WHERE sport='NCAAB' AND market='total' AND side='YES' AND line IS NOT NULL
      GROUP BY 1
    """).df()
    con.close()
    f["tip_utc"] = pd.to_datetime(f.start_utc, utc=True, errors="coerce")
    f["date_et"] = f.tip_utc.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    f["start_date_et"] = pd.to_datetime(f.tip_utc).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    f["season"] = f["season"].astype(str)
    # map season labels: 2023->2023-24? fs_ncaab_features season 2023 means 2022-23; 2024 means 2023-24; 2025->2024-25; 2026->2025-26; 2027->2026-27
    season_map = {"2023": "2022-23", "2024": "2023-24", "2025": "2024-25", "2026": "2025-26", "2027": "2026-27"}
    f["season_label"] = f["season"].map(season_map)
    f = f.merge(cl[["gid", "close_line", "n_rows"]], on="gid", how="left")
    print("NCAAB games:", len(f), "by season_label:", f.season_label.value_counts().to_dict())
    print("date range:", f.date_et.min(), f.date_et.max(), "close coverage by season:",
          f.groupby("season_label").close_line.apply(lambda s: float(s.notna().mean())).round(3).to_dict())
    print("close line mean/std:", float(f.close_line.mean()), float(f.close_line.std()),
          "actual total mean/std:", float(f.actual_total.mean()), float(f.actual_total.std()))
    # sanity: actual_total - close
    d = (f.actual_total - f.close_line).dropna()
    print("actual-close mean/sd:", float(d.mean()), float(d.std()))
    print("tempo mean/sd:", float(f.actual_pace.mean()), float(f.actual_pace.std()))
    f.to_parquet(OUT / "ncaab_games_raw.parquet", index=False)

if __name__ == "__main__":
    main()
