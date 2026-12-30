#!/usr/bin/env python3
"""Memory-safe Round 2 Gap-Attack PIT Feature Builder (arg_max/arg_min, 2GB DuckDB cap)."""
import gc
from pathlib import Path
import duckdb, numpy as np, pandas as pd

DATA_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
R2_DIR = Path("/workspace/master-betting/research/main_line_75/datasets_r2")
R2_DIR.mkdir(parents=True, exist_ok=True)
LAKE = "/workspace/master-betting/data/lake/lake.duckdb"
HOLDOUT_START = "2026-12-28"
SHARP_SQL = "('circa', 'betonlineag', 'lowvig', 'pinnacle', 'bookmaker', 'heritage', 'bovada')"


def get_con():
    con = duckdb.connect(LAKE, read_only=True)
    con.execute("SET memory_limit='2GB'; SET threads=2;")
    return con


def build_mlb_r2():
    print("=== 1. MLB R2 (Retrosheet Starting Pitchers + Umpire + Park) ===", flush=True)
    con = get_con()
    rc = [r[0] for r in con.execute("DESCRIBE mlb_retrosheet_gamelog").fetchall()]
    v_sp = next((c for c in rc if "visiting_starting_pitcher_id" in c.lower() or "v_starting_pitcher_id" in c.lower() or c == "visiting_sp_id"), None)
    h_sp = next((c for c in rc if "home_starting_pitcher_id" in c.lower() or "h_starting_pitcher_id" in c.lower() or c == "home_sp_id"), None)
    hp_ump = next((c for c in rc if "hp_ump" in c.lower() and "id" in c.lower()), None)
    dn_c = next((c for c in rc if "day_night" in c.lower()), None)
    print(f"  Matched cols: v_sp={v_sp}, h_sp={h_sp}, hp_ump={hp_ump}, dn={dn_c}", flush=True)

    mlb = pd.read_parquet(DATA_DIR / "mlb_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)
    if v_sp and h_sp:
        sel = [c for c in ["date", "visiting_team", "home_team", "visiting_score", "home_score", v_sp, h_sp, hp_ump, dn_c] if c]
        retro = con.execute(f"SELECT {', '.join(sel)} FROM mlb_retrosheet_gamelog WHERE CAST(date AS VARCHAR) >= '20200101' AND CAST(date AS VARCHAR) < '20261228' ORDER BY date").df()
        dstr = retro["date"].astype(str).str.replace("-", "", regex=False)
        retro["game_date"] = dstr.str[:4] + "-" + dstr.str[4:6] + "-" + dstr.str[6:8]
        retro = retro[retro["game_date"] < HOLDOUT_START].sort_values("game_date").reset_index(drop=True)

        prows = []
        for r in retro.itertuples(index=False):
            gd = r.game_date
            vs, hs = float(r.visiting_score), float(r.home_score)
            vp, hp = getattr(r, v_sp), getattr(r, h_sp)
            if pd.notna(vp): prows.append((gd, str(vp), hs, 1.0 if vs > hs else 0.0))
            if pd.notna(hp): prows.append((gd, str(hp), vs, 1.0 if hs > vs else 0.0))
        pdf = pd.DataFrame(prows, columns=["game_date", "pid", "ra", "win"]).sort_values(["pid", "game_date"])
        pg = pdf.groupby("pid", sort=False)
        pdf["sp_l5_ra"] = pg["ra"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        pdf["sp_l10_ra"] = pg["ra"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        pdf["sp_l10_wp"] = pg["win"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        pdf["sp_starts"] = pg.cumcount()
        pdf_dedup = pdf.drop_duplicates(["game_date", "pid"], keep="first")

        retro = retro.merge(
            pdf_dedup.rename(columns={"pid": h_sp, "sp_l5_ra": "h_sp_l5_ra", "sp_l10_ra": "h_sp_l10_ra", "sp_l10_wp": "h_sp_l10_wp", "sp_starts": "h_sp_starts"}),
            on=["game_date", h_sp], how="left"
        ).merge(
            pdf_dedup.rename(columns={"pid": v_sp, "sp_l5_ra": "a_sp_l5_ra", "sp_l10_ra": "a_sp_l10_ra", "sp_l10_wp": "a_sp_l10_wp", "sp_starts": "a_sp_starts"}),
            on=["game_date", v_sp], how="left"
        )
        if hp_ump:
            retro["tot_runs"] = retro["home_score"] + retro["visiting_score"]
            retro["ump_avg_runs"] = retro.groupby(hp_ump)["tot_runs"].transform(lambda s: s.shift(1).rolling(40, min_periods=10).mean())
        if dn_c:
            retro["is_night"] = (retro[dn_c].astype(str).str.upper() == "N").astype(float)

        m_tmp = mlb[["game_date", "home_team", "home_score", "away_score"]].merge(
            retro[["game_date", "home_team", "home_score", "visiting_score"]].rename(columns={"home_team": "retro_h", "visiting_score": "away_score"}),
            on=["game_date", "home_score", "away_score"], how="inner"
        )
        code_map = m_tmp.groupby("retro_h")["home_team"].agg(lambda s: s.value_counts().index[0]).to_dict()
        retro["home_team_full"] = retro["home_team"].map(code_map)
        retro["away_team_full"] = retro["visiting_team"].map(code_map)
        keep_r = ["game_date", "home_team_full", "away_team_full", "h_sp_l5_ra", "h_sp_l10_ra", "h_sp_l10_wp", "h_sp_starts",
                  "a_sp_l5_ra", "a_sp_l10_ra", "a_sp_l10_wp", "a_sp_starts"]
        if "ump_avg_runs" in retro.columns: keep_r.append("ump_avg_runs")
        if "is_night" in retro.columns: keep_r.append("is_night")
        retro_j = retro[keep_r].dropna(subset=["home_team_full", "away_team_full"]).drop_duplicates(["game_date", "home_team_full", "away_team_full"], keep="first")
        mlb = mlb.merge(retro_j, left_on=["game_date", "home_team", "away_team"], right_on=["game_date", "home_team_full", "away_team_full"], how="left").drop(columns=["home_team_full", "away_team_full"], errors="ignore")
        mlb["sp_ra_diff_l10"] = mlb["a_sp_l10_ra"] - mlb["h_sp_l10_ra"]
        mlb["sp_ra_diff_l5"] = mlb["a_sp_l5_ra"] - mlb["h_sp_l5_ra"]
        mlb["sp_wp_diff_l10"] = mlb["h_sp_l10_wp"] - mlb["a_sp_l10_wp"]
        mlb["sp_ra_sum_l10"] = mlb["h_sp_l10_ra"] + mlb["a_sp_l10_ra"]
        mlb["sp_total_gap"] = mlb["sp_ra_sum_l10"] - mlb["total_line"]
        print(f"  MLB SP match rate: {mlb['h_sp_l10_ra'].notna().mean():.1%}, cols={len(mlb.columns)}", flush=True)
    assert str(mlb["game_date"].max())[:10] < HOLDOUT_START
    mlb.to_parquet(R2_DIR / "mlb_r2_pit.parquet", index=False)
    con.close()
    gc.collect()


def build_nfl_r2():
    print("=== 2. NFL R2 (Extended 8-Season + Pregame Steam) ===", flush=True)
    con = get_con()
    nfl = pd.read_parquet(DATA_DIR / "nfl_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)
    q = f"""
    WITH bk AS (
        SELECT event_id, CAST(SUBSTR(commence_time,1,10) AS VARCHAR) AS utc_date,
               home_team, away_team, bookmaker, market, outcome,
               arg_max(point, snapshot_ts) AS c_pt,
               arg_min(point, snapshot_ts) AS o_pt
        FROM oddsapi_nfl_game_snapshots
        WHERE commence_time < '{HOLDOUT_START}' AND snapshot_ts < commence_time
          AND COALESCE(book_last_update, snapshot_ts) < commence_time
          AND market IN ('spreads', 'totals') AND point IS NOT NULL
        GROUP BY event_id, utc_date, home_team, away_team, bookmaker, market, outcome
    )
    SELECT utc_date, home_team, away_team,
           MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN c_pt - o_pt END) AS oa_spread_move,
           MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN c_pt - o_pt END) AS oa_total_move,
           MEDIAN(CASE WHEN market='spreads' AND outcome=home_team AND bookmaker IN {SHARP_SQL} THEN c_pt END)
             - MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN c_pt END) AS sharp_spread_diff,
           MEDIAN(CASE WHEN market='totals' AND outcome='Over' AND bookmaker IN {SHARP_SQL} THEN c_pt END)
             - MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN c_pt END) AS sharp_total_diff
    FROM bk GROUP BY event_id, utc_date, home_team, away_team
    """
    nfl_st = con.execute(q).df()
    NFL_MAP = {
        "Arizona Cardinals":"ARI","Atlanta Falcons":"ATL","Baltimore Ravens":"BAL","Buffalo Bills":"BUF",
        "Carolina Panthers":"CAR","Chicago Bears":"CHI","Cincinnati Bengals":"CIN","Cleveland Browns":"CLE",
        "Dallas Cowboys":"DAL","Denver Broncos":"DEN","Detroit Lions":"DET","Green Bay Packers":"GB",
        "Houston Texans":"HOU","Indianapolis Colts":"IND","Jacksonville Jaguars":"JAX","Kansas City Chiefs":"KC",
        "Las Vegas Raiders":"LV","Los Angeles Chargers":"LAC","Los Angeles Rams":"LA","Miami Dolphins":"MIA",
        "Minnesota Vikings":"MIN","New England Patriots":"NE","New Orleans Saints":"NO","New York Giants":"NYG",
        "New York Jets":"NYJ","Philadelphia Eagles":"PHI","Pittsburgh Steelers":"PIT","San Francisco 49ers":"SF",
        "Seattle Seahawks":"SEA","Tampa Bay Buccaneers":"TB","Tennessee Titans":"TEN","Washington Commanders":"WAS",
    }
    nfl_st["h_abbr"] = nfl_st["home_team"].map(NFL_MAP)
    nfl_st["a_abbr"] = nfl_st["away_team"].map(NFL_MAP)
    nfl_st["game_date"] = nfl_st["utc_date"]
    m1 = nfl_st.copy()
    m1["game_date"] = (pd.to_datetime(m1["utc_date"]) - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    st_all = pd.concat([nfl_st, m1], ignore_index=True).dropna(subset=["h_abbr", "a_abbr"]).drop_duplicates(["game_date", "h_abbr", "a_abbr"])
    nfl = nfl.merge(
        st_all[["game_date", "h_abbr", "a_abbr", "oa_spread_move", "oa_total_move", "sharp_spread_diff", "sharp_total_diff"]],
        left_on=["game_date", "home_team", "away_team"], right_on=["game_date", "h_abbr", "a_abbr"], how="left"
    ).drop(columns=["h_abbr", "a_abbr"], errors="ignore")
    print(f"  NFL R2 rows={len(nfl):,}, cols={len(nfl.columns)}, steam(2024-26)={nfl[nfl['season']>=2024]['oa_spread_move'].notna().mean():.1%}", flush=True)
    assert str(nfl["game_date"].max())[:10] < HOLDOUT_START
    nfl.to_parquet(R2_DIR / "nfl_r2_pit.parquet", index=False)
    con.close()
    gc.collect()


def build_nba_r2():
    print("=== 3. NBA R2 (Vacated Rotation Minutes + Fatigue + Steam Interactions) ===", flush=True)
    con = get_con()
    nba = pd.read_parquet(DATA_DIR / "nba_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)
    # Compute vacated minutes in DuckDB directly (ultra-low RAM!)
    vac = con.execute(f"""
        WITH p AS (
            SELECT game_id, season, CAST(game_date AS VARCHAR) AS game_date,
                   team_abbreviation AS team_abbr, athlete_id,
                   COALESCE(TRY_CAST(minutes AS DOUBLE), 0.0) AS mins
            FROM nba_player_box
            WHERE CAST(game_date AS VARCHAR) >= '2015-10-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
              AND COALESCE(TRY_CAST(minutes AS DOUBLE), 0.0) > 0
        ),
        r AS (
            SELECT game_id, team_abbr,
                   AVG(mins) OVER (PARTITION BY athlete_id, season ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING) AS l10_min
            FROM p
        )
        SELECT game_id, team_abbr,
               SUM(COALESCE(l10_min, 0.0)) AS active_exp_min,
               LEAST(140.0, GREATEST(-30.0, 240.0 - SUM(COALESCE(l10_min, 0.0)))) AS vacated_min_est
        FROM r GROUP BY game_id, team_abbr
    """).df()
    nba = nba.merge(vac.rename(columns={"team_abbr": "home_team", "vacated_min_est": "h_vacated_min", "active_exp_min": "h_active_exp_min"}), on=["game_id", "home_team"], how="left")
    nba = nba.merge(vac.rename(columns={"team_abbr": "away_team", "vacated_min_est": "a_vacated_min", "active_exp_min": "a_active_exp_min"}), on=["game_id", "away_team"], how="left")
    nba["vacated_min_diff"] = nba["h_vacated_min"] - nba["a_vacated_min"]
    nba["vacated_min_sum"] = nba["h_vacated_min"] + nba["a_vacated_min"]
    nba["steam_x_sharp_sp"] = nba["spread_move"].fillna(0) * nba["sharp_spread_diff"].fillna(0)
    print(f"  NBA R2 rows={len(nba):,}, cols={len(nba.columns)}, vacated_min non-null={nba['h_vacated_min'].notna().mean():.1%}", flush=True)
    assert str(nba["game_date"].max())[:10] < HOLDOUT_START
    nba.to_parquet(R2_DIR / "nba_r2_pit.parquet", index=False)
    con.close()
    gc.collect()


def build_ncaab_r2():
    print("=== 4. NCAAB R2 (Pregame Steam + Sharp-vs-Soft Divergence) ===", flush=True)
    con = get_con()
    ncaab = pd.read_parquet(DATA_DIR / "ncaab_games_pit.parquet").sort_values(["game_date", "game_id"]).reset_index(drop=True)
    q = f"""
    WITH bk AS (
        SELECT event_id, CAST(SUBSTR(commence_time,1,10) AS VARCHAR) AS utc_date,
               home_team, away_team, bookmaker, market, outcome,
               arg_max(point, snapshot_ts) AS c_pt,
               arg_min(point, snapshot_ts) AS o_pt
        FROM oddsapi_ncaab_game_snapshots
        WHERE commence_time < '{HOLDOUT_START}' AND snapshot_ts < commence_time
          AND COALESCE(book_last_update, snapshot_ts) < commence_time
          AND market IN ('spreads', 'totals') AND point IS NOT NULL
        GROUP BY event_id, utc_date, home_team, away_team, bookmaker, market, outcome
    ),
    ev AS (
        SELECT event_id, utc_date, home_team, away_team,
               MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN c_pt - o_pt END) AS oa_spread_move,
               MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN c_pt - o_pt END) AS oa_total_move,
               MEDIAN(CASE WHEN market='spreads' AND outcome=home_team AND bookmaker IN {SHARP_SQL} THEN c_pt END)
                 - MEDIAN(CASE WHEN market='spreads' AND outcome=home_team THEN c_pt END) AS sharp_spread_diff,
               MEDIAN(CASE WHEN market='totals' AND outcome='Over' AND bookmaker IN {SHARP_SQL} THEN c_pt END)
                 - MEDIAN(CASE WHEN market='totals' AND outcome='Over' THEN c_pt END) AS sharp_total_diff
        FROM bk GROUP BY event_id, utc_date, home_team, away_team
    ),
    sc AS (
        SELECT id AS game_id, CAST(game_date AS VARCHAR) AS game_date, home_display_name, away_display_name
        FROM ncaab_schedule
        WHERE CAST(game_date AS VARCHAR) >= '2024-10-01' AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
    )
    SELECT sc.game_id, ev.oa_spread_move, ev.oa_total_move, ev.sharp_spread_diff, ev.sharp_total_diff
    FROM ev INNER JOIN sc
      ON LOWER(ev.home_team) = LOWER(sc.home_display_name)
     AND LOWER(ev.away_team) = LOWER(sc.away_display_name)
     AND ABS(DATE_DIFF('day', CAST(sc.game_date AS DATE), CAST(ev.utc_date AS DATE))) <= 1
    QUALIFY ROW_NUMBER() OVER (PARTITION BY sc.game_id ORDER BY ABS(COALESCE(ev.oa_spread_move, 0)) DESC) = 1
    """
    cb_st = con.execute(q).df()
    ncaab = ncaab.merge(cb_st, on="game_id", how="left")
    print(f"  NCAAB R2 rows={len(ncaab):,}, cols={len(ncaab.columns)}, steam matched={len(cb_st):,} ({ncaab['oa_spread_move'].notna().mean():.1%})", flush=True)
    assert str(ncaab["game_date"].max())[:10] < HOLDOUT_START
    ncaab.to_parquet(R2_DIR / "ncaab_r2_pit.parquet", index=False)
    con.close()
    gc.collect()


if __name__ == "__main__":
    build_mlb_r2()
    build_nfl_r2()
    build_nba_r2()
    build_ncaab_r2()
    print("ALL ROUND 2 GAP-ATTACK DATASETS COMPLETE.")
