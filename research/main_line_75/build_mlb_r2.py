#!/usr/bin/env python3
"""Fast DuckDB-native MLB R2 PIT dataset: Retrosheet starting pitchers (c101/c103), HP umpire (c77), park factor (c16), day/night (c12)."""
from pathlib import Path
import duckdb, numpy as np, pandas as pd

DATA_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
R2_DIR = Path("/workspace/master-betting/research/main_line_75/datasets_r2")
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"

con = duckdb.connect(LAKE, read_only=True)
con.execute("SET memory_limit='2GB'; SET threads=2;")

mlb = pd.read_parquet(DATA_DIR / "mlb_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)

retro = con.execute("""
    WITH base AS (
        SELECT
            SUBSTR(REPLACE(CAST(date AS VARCHAR), '-', ''), 1, 4) || '-' ||
            SUBSTR(REPLACE(CAST(date AS VARCHAR), '-', ''), 5, 2) || '-' ||
            SUBSTR(REPLACE(CAST(date AS VARCHAR), '-', ''), 7, 2) AS game_date,
            game_number,
            visiting_team, home_team,
            CAST(visiting_score AS DOUBLE) AS visiting_score,
            CAST(home_score AS DOUBLE) AS home_score,
            c12 AS day_night, c16 AS park_id, c77 AS hp_ump_id,
            c101 AS v_sp_id, c103 AS h_sp_id
        FROM mlb_retrosheet_gamelog
        WHERE CAST(date AS VARCHAR) >= '20180101' AND CAST(date AS VARCHAR) < '20261228'
    ),
    starts AS (
        SELECT game_date, game_number, v_sp_id AS pid, home_score AS ra, (visiting_score - home_score) AS margin,
               CASE WHEN visiting_score > home_score THEN 1.0 ELSE 0.0 END AS win
        FROM base WHERE v_sp_id IS NOT NULL
        UNION ALL
        SELECT game_date, game_number, h_sp_id AS pid, visiting_score AS ra, (home_score - visiting_score) AS margin,
               CASE WHEN home_score > visiting_score THEN 1.0 ELSE 0.0 END AS win
        FROM base WHERE h_sp_id IS NOT NULL
    ),
    sp_roll AS (
        SELECT game_date, game_number, pid,
               AVG(ra) OVER (PARTITION BY pid ORDER BY game_date, game_number ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING) AS sp_l5_ra,
               AVG(ra) OVER (PARTITION BY pid ORDER BY game_date, game_number ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS sp_l10_ra,
               AVG(ra) OVER (PARTITION BY pid ORDER BY game_date, game_number ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) AS sp_l20_ra,
               AVG(win) OVER (PARTITION BY pid ORDER BY game_date, game_number ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS sp_l10_wp,
               AVG(margin) OVER (PARTITION BY pid ORDER BY game_date, game_number ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS sp_l10_margin,
               COUNT(*) OVER (PARTITION BY pid ORDER BY game_date, game_number ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS sp_starts
        FROM starts
    ),
    sp_dedup AS (
        SELECT game_date, pid,
               FIRST(sp_l5_ra) AS sp_l5_ra, FIRST(sp_l10_ra) AS sp_l10_ra, FIRST(sp_l20_ra) AS sp_l20_ra,
               FIRST(sp_l10_wp) AS sp_l10_wp, FIRST(sp_l10_margin) AS sp_l10_margin, FIRST(sp_starts) AS sp_starts
        FROM sp_roll GROUP BY game_date, pid
    ),
    u_p AS (
        SELECT b.*,
               AVG(home_score + visiting_score) OVER (PARTITION BY hp_ump_id ORDER BY game_date, game_number ROWS BETWEEN 40 PRECEDING AND 1 PRECEDING) AS retro_ump_avg_runs,
               AVG(home_score + visiting_score) OVER (PARTITION BY park_id ORDER BY game_date, game_number ROWS BETWEEN 80 PRECEDING AND 1 PRECEDING) AS retro_park_avg_runs,
               CASE WHEN UPPER(day_night) = 'N' THEN 1.0 ELSE 0.0 END AS retro_is_night
        FROM base b
    )
    SELECT u.game_date, u.visiting_team, u.home_team, u.visiting_score, u.home_score,
           u.retro_ump_avg_runs, u.retro_park_avg_runs, u.retro_is_night,
           hs.sp_l5_ra AS h_sp_l5_ra, hs.sp_l10_ra AS h_sp_l10_ra, hs.sp_l20_ra AS h_sp_l20_ra,
           hs.sp_l10_wp AS h_sp_l10_wp, hs.sp_l10_margin AS h_sp_l10_margin, hs.sp_starts AS h_sp_starts,
           vs.sp_l5_ra AS a_sp_l5_ra, vs.sp_l10_ra AS a_sp_l10_ra, vs.sp_l20_ra AS a_sp_l20_ra,
           vs.sp_l10_wp AS a_sp_l10_wp, vs.sp_l10_margin AS a_sp_l10_margin, vs.sp_starts AS a_sp_starts
    FROM u_p u
    LEFT JOIN sp_dedup hs ON u.game_date = hs.game_date AND u.h_sp_id = hs.pid
    LEFT JOIN sp_dedup vs ON u.game_date = vs.game_date AND u.v_sp_id = vs.pid
    WHERE u.game_date >= '2020-01-01' AND u.game_date < '2026-12-28'
""").df()

m_tmp = mlb[["game_date", "home_team", "home_score", "away_score"]].merge(
    retro[["game_date", "home_team", "home_score", "visiting_score"]].rename(columns={"home_team": "retro_h", "visiting_score": "away_score"}),
    on=["game_date", "home_score", "away_score"], how="inner"
)
code_map = m_tmp.groupby("retro_h")["home_team"].agg(lambda s: s.value_counts().index[0]).to_dict()
retro["home_team_full"] = retro["home_team"].map(code_map)
retro["away_team_full"] = retro["visiting_team"].map(code_map)

keep_r = [
    "game_date", "home_team_full", "away_team_full",
    "h_sp_l5_ra", "h_sp_l10_ra", "h_sp_l20_ra", "h_sp_l10_wp", "h_sp_l10_margin", "h_sp_starts",
    "a_sp_l5_ra", "a_sp_l10_ra", "a_sp_l20_ra", "a_sp_l10_wp", "a_sp_l10_margin", "a_sp_starts",
    "retro_ump_avg_runs", "retro_park_avg_runs", "retro_is_night"
]
retro_j = retro[keep_r].dropna(subset=["home_team_full", "away_team_full"]).drop_duplicates(["game_date", "home_team_full", "away_team_full"], keep="first")
mlb = mlb.merge(retro_j, left_on=["game_date", "home_team", "away_team"], right_on=["game_date", "home_team_full", "away_team_full"], how="left").drop(columns=["home_team_full", "away_team_full"], errors="ignore")

mlb["sp_ra_diff_l10"] = mlb["a_sp_l10_ra"] - mlb["h_sp_l10_ra"]
mlb["sp_ra_diff_l20"] = mlb["a_sp_l20_ra"] - mlb["h_sp_l20_ra"]
mlb["sp_ra_diff_l5"] = mlb["a_sp_l5_ra"] - mlb["h_sp_l5_ra"]
mlb["sp_wp_diff_l10"] = mlb["h_sp_l10_wp"] - mlb["a_sp_l10_wp"]
mlb["sp_margin_diff_l10"] = mlb["h_sp_l10_margin"] - mlb["a_sp_l10_margin"]
mlb["sp_ra_sum_l10"] = mlb["h_sp_l10_ra"] + mlb["a_sp_l10_ra"]
mlb["sp_total_gap"] = mlb["sp_ra_sum_l10"] - mlb["total_line"]
mlb["retro_park_total_gap"] = mlb["retro_park_avg_runs"] - mlb["total_line"]
mlb["retro_ump_total_gap"] = mlb["retro_ump_avg_runs"] - mlb["total_line"]

print(f"MLB R2 rows={len(mlb):,}, cols={len(mlb.columns)}")
print(f"  h_sp_l10_ra match: {mlb['h_sp_l10_ra'].notna().mean():.1%}")
print(f"  retro_ump_avg_runs match: {mlb['retro_ump_avg_runs'].notna().mean():.1%}")
print(f"  retro_park_avg_runs match: {mlb['retro_park_avg_runs'].notna().mean():.1%}")
print(f"  by season SP match: {mlb.groupby('season')['h_sp_l10_ra'].apply(lambda s: round(s.notna().mean(), 3)).to_dict()}")
assert str(mlb["game_date"].max())[:10] < HOLDOUT_START
mlb.to_parquet(R2_DIR / "mlb_r2_pit.parquet", index=False)
