"""FBQ-AC1228-3 light prep: join ESPN pregame game lines (total, home spread, finals)
to the fs_nba_base player-points panel by ESPN game id. Output small parquet files.
Read-only on all inputs. ET slate dates derived from UTC start times (no [:10] slicing)."""
import json
import sys
from pathlib import Path

import pandas as pd
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/fbq_ac1228_3_work/inputs"
OUT.mkdir(parents=True, exist_ok=True)
ET = ZoneInfo("America/New_York")

espn = pd.read_csv(ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
espn["start_dt"] = pd.to_datetime(espn["start_utc"], utc=True)
espn["slate_date"] = espn["start_dt"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
espn["gid"] = espn["event_id"].astype("int64").astype(str)
g = espn[["season", "gid", "slate_date", "home_team", "away_team", "home_score", "away_score",
          "home_spread", "total", "provider", "n_pregame_providers"]].copy()
g = g.dropna(subset=["home_spread", "total", "home_score", "away_score"])
g.to_parquet(OUT / "espn_game_lines.parquet", index=False)

fs = pd.read_parquet(ROOT / "research/runpod_gpu/batch14_build/data/fs_nba_base.parquet")
fs = fs[fs["stat"] == "pts"].copy()
fs["gid"] = fs["gid"].astype(str)
cols = ["season", "gid", "date_et", "pid", "player", "team", "opp", "h", "a", "line", "nv_over",
        "po", "pu", "best_po", "best_pu", "nbooks_all", "lead_min", "actual", "min", "pts", "n_prior",
        "mean_stat", "med_stat", "sd_stat", "min_mean", "min_sd"]
fs = fs[[c for c in cols if c in fs.columns]]
fs.to_parquet(OUT / "fs_pts_players.parquet", index=False)

gids_fs = set(fs["gid"].unique())
gids_espn = set(g["gid"].unique())
print(json.dumps({
    "espn_games_clean": int(len(g)),
    "espn_by_season": g["season"].value_counts().sort_index().to_dict(),
    "fs_pts_rows": int(len(fs)),
    "fs_games": int(len(gids_fs)),
    "fs_games_matched_espn": int(len(gids_fs & gids_espn)),
    "fs_by_season": fs.groupby("season")["gid"].nunique().to_dict(),
    "fs_date_range": [str(fs["date_et"].min()), str(fs["date_et"].max())],
    "espn_date_range": [g["slate_date"].min(), g["slate_date"].max()],
}, default=str, indent=1))
