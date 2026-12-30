#!/usr/bin/env python3
"""
GB-210 Round 2 Dataset Exporter (Memory-Safe Streaming DuckDB ARG_MIN/ARG_MAX, Pre-Holdout < 2026-12-28):
1. Enriches NBA, NCAAB, NFL spread & total societies with ALL 5 winning Round 1 feature families:
   - Vacated / missing rotation minutes & short-window usage (strictly lagged from player_box + prop_dataset)
   - Sharp-vs-soft book divergence & cross-book skew (from oddsapi_*_game_snapshots)
   - Opening-to-closing steam (from oddsapi_*_game_snapshots + PIT spread/total moves)
   - Referee crew_z / ref_over_rate
   - Short-window efficiency / pace / EPA acceleration
2. Exports REAL OddsAPI 0.87-0.92 alternate lines (price -1150..-670) joined to actual outcomes
   for alternate_spreads, alternate_totals, and NBA player_*_alternate.
"""
import gc
import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
LAKE = ROOT / "data/lake/lake.duckdb"
ML75_DATA = ROOT / "research/main_line_75/datasets"
PROP_PARQUET = ROOT / "research/runpod_gpu/batch22_build/data/prop_dataset.parquet"
OUT_DIR = ROOT / "research/bettor_society/data_r2"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HOLDOUT_DATE = "2026-12-28"
SHARP_BOOKS = ("pinnacle", "lowvig", "matchbook", "betonlineag", "bookmaker", "circa")
SOFT_BOOKS = ("draftkings", "fanduel", "betmgm", "bovada", "betrivers", "williamhill_us", "espnbet")

def norm_team(s: pd.Series) -> pd.Series:
    return (
        s.astype(str).str.lower()
        .str.replace(r"[^a-z0-9 ]", "", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

def extract_oddsapi_game_features(con, sport: str) -> pd.DataFrame:
    """Streaming ARG_MIN/ARG_MAX aggregation — O(events) memory, zero window OOM!"""
    t = f"oddsapi_{sport}_game_snapshots"
    sharp_sql = ",".join(f"'{b}'" for b in SHARP_BOOKS)
    soft_sql = ",".join(f"'{b}'" for b in SOFT_BOOKS)
    df = con.execute(f"""
        WITH per_book AS (
            SELECT
                event_id,
                ANY_VALUE(CAST(SUBSTR(commence_time, 1, 10) AS DATE)) AS game_date,
                ANY_VALUE(home_team) AS home_team,
                ANY_VALUE(away_team) AS away_team,
                bookmaker,
                market,
                ARG_MIN(point, snapshot_ts) AS open_pt,
                ARG_MAX(point, snapshot_ts) AS close_pt,
                ARG_MIN(CASE WHEN price < 0 THEN (-price)/(-price + 100.0) ELSE 100.0/(price + 100.0) END, snapshot_ts) AS open_p,
                ARG_MAX(CASE WHEN price < 0 THEN (-price)/(-price + 100.0) ELSE 100.0/(price + 100.0) END, snapshot_ts) AS close_p,
                COUNT(*) AS n_snaps
            FROM {t}
            WHERE commence_time < '{HOLDOUT_DATE}'
              AND snapshot_ts <= commence_time
              AND price IS NOT NULL
              AND (
                  (market = 'spreads' AND outcome = home_team)
                  OR (market = 'totals' AND LOWER(outcome) = 'over')
                  OR (market = 'h2h' AND outcome = home_team)
              )
            GROUP BY 1, 5, 6
        )
        SELECT
            event_id,
            ANY_VALUE(game_date) AS game_date,
            ANY_VALUE(home_team) AS home_team,
            ANY_VALUE(away_team) AS away_team,
            -- Spread features
            MEDIAN(CASE WHEN market='spreads' THEN close_pt END) AS oa_close_spread,
            STDDEV(CASE WHEN market='spreads' THEN close_pt END) AS oa_spread_std,
            MAX(CASE WHEN market='spreads' THEN close_pt END) - MIN(CASE WHEN market='spreads' THEN close_pt END) AS oa_spread_range,
            AVG(CASE WHEN market='spreads' AND bookmaker IN ({sharp_sql}) THEN close_pt END) -
            AVG(CASE WHEN market='spreads' AND bookmaker IN ({soft_sql}) THEN close_pt END) AS oa_sharp_minus_soft_spread,
            AVG(CASE WHEN market='spreads' AND bookmaker IN ({sharp_sql}) THEN close_p END) -
            AVG(CASE WHEN market='spreads' AND bookmaker IN ({soft_sql}) THEN close_p END) AS oa_sharp_minus_soft_sp_p,
            AVG(CASE WHEN market='spreads' THEN close_p END) - MEDIAN(CASE WHEN market='spreads' THEN close_p END) AS oa_sp_p_skew,
            MEDIAN(CASE WHEN market='spreads' THEN close_pt END) - MEDIAN(CASE WHEN market='spreads' THEN open_pt END) AS oa_spread_steam,
            COUNT(DISTINCT CASE WHEN market='spreads' THEN bookmaker END) AS oa_nbooks_sp,
            SUM(CASE WHEN market='spreads' THEN n_snaps ELSE 0 END) AS oa_n_snaps,
            -- Total features
            MEDIAN(CASE WHEN market='totals' THEN close_pt END) AS oa_close_total,
            STDDEV(CASE WHEN market='totals' THEN close_pt END) AS oa_total_std,
            MAX(CASE WHEN market='totals' THEN close_pt END) - MIN(CASE WHEN market='totals' THEN close_pt END) AS oa_total_range,
            AVG(CASE WHEN market='totals' AND bookmaker IN ({sharp_sql}) THEN close_pt END) -
            AVG(CASE WHEN market='totals' AND bookmaker IN ({soft_sql}) THEN close_pt END) AS oa_sharp_minus_soft_total,
            AVG(CASE WHEN market='totals' AND bookmaker IN ({sharp_sql}) THEN close_p END) -
            AVG(CASE WHEN market='totals' AND bookmaker IN ({soft_sql}) THEN close_p END) AS oa_sharp_minus_soft_tot_p,
            AVG(CASE WHEN market='totals' THEN close_p END) - MEDIAN(CASE WHEN market='totals' THEN close_p END) AS oa_tot_p_skew,
            MEDIAN(CASE WHEN market='totals' THEN close_pt END) - MEDIAN(CASE WHEN market='totals' THEN open_pt END) AS oa_total_steam,
            -- H2H steam
            AVG(CASE WHEN market='h2h' THEN close_p END) - AVG(CASE WHEN market='h2h' THEN open_p END) AS oa_ml_steam
        FROM per_book
        GROUP BY 1
    """).df()
    print(f"[ODDSAPI_SNAP] {sport}: {len(df)} events with steam + sharp-vs-soft features", flush=True)
    return df

def extract_nba_rotation_and_crew(con) -> tuple[pd.DataFrame, pd.DataFrame]:
    rot = con.execute(f"""
        WITH per_team_game AS (
            SELECT
                game_id, team_id, game_date,
                SUM(CASE WHEN minutes >= 20 THEN 1 ELSE 0 END) AS n_rot_players,
                MAX(COALESCE(field_goals_attempted, 0) + 0.44 * COALESCE(free_throws_attempted, 0) + COALESCE(turnovers, 0)) AS top1_usg,
                SUM(COALESCE(field_goals_attempted, 0) + 0.44 * COALESCE(free_throws_attempted, 0) + COALESCE(turnovers, 0)) AS team_usg
            FROM nba_player_box
            WHERE game_date >= '2015-01-01' AND game_date < '{HOLDOUT_DATE}' AND minutes IS NOT NULL AND minutes > 0
            GROUP BY 1, 2, 3
        ),
        lagged AS (
            SELECT
                game_id, team_id,
                AVG(n_rot_players) OVER w5 AS l5_rot_size,
                AVG(top1_usg / NULLIF(team_usg, 0)) OVER w5 AS l5_star_usg_share,
                AVG(top1_usg / NULLIF(team_usg, 0)) OVER w15 AS l15_star_usg_share,
                LAG(n_rot_players, 1) OVER (PARTITION BY team_id ORDER BY game_date, game_id) -
                    AVG(n_rot_players) OVER w10 AS prev_rot_shock
            FROM per_team_game
            WINDOW
                w5 AS (PARTITION BY team_id ORDER BY game_date, game_id ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
                w10 AS (PARTITION BY team_id ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING),
                w15 AS (PARTITION BY team_id ORDER BY game_date, game_id ROWS BETWEEN 15 PRECEDING AND 1 PRECEDING)
        )
        SELECT
            g.game_id,
            lh.l5_rot_size AS f_h_l5_rot_size, la.l5_rot_size AS f_a_l5_rot_size,
            (lh.l5_rot_size - la.l5_rot_size) AS f_d_rot_size,
            lh.l5_star_usg_share AS f_h_star_usg, la.l5_star_usg_share AS f_a_star_usg,
            (lh.l5_star_usg_share - lh.l15_star_usg_share) AS f_h_usg_accel,
            (la.l5_star_usg_share - la.l15_star_usg_share) AS f_a_usg_accel,
            lh.prev_rot_shock AS f_h_rot_shock, la.prev_rot_shock AS f_a_rot_shock
        FROM gold_nba_team_features g
        JOIN gold_nba_team_features ga ON g.game_id = ga.game_id AND g.is_home = TRUE AND ga.is_home = FALSE
        LEFT JOIN lagged lh ON g.game_id = lh.game_id AND g.team_id = lh.team_id
        LEFT JOIN lagged la ON ga.game_id = la.game_id AND ga.team_id = la.team_id
        WHERE g.is_holdout = FALSE AND g.season >= 2016 AND g.game_date < '{HOLDOUT_DATE}'
    """).df()

    prop_game = con.execute(f"""
        SELECT
            CAST(game_id AS BIGINT) AS game_id,
            AVG(crew_z) AS f_crew_z,
            AVG(CASE WHEN home_away = 'home' THEN vacated_min END) AS f_h_vacated_min,
            AVG(CASE WHEN home_away = 'away' THEN vacated_min END) AS f_a_vacated_min,
            AVG(CASE WHEN home_away = 'home' THEN own_miss END) AS f_h_own_miss,
            AVG(CASE WHEN home_away = 'away' THEN own_miss END) AS f_a_own_miss,
            AVG(CASE WHEN home_away = 'home' THEN r_usg_pm5 END) AS f_h_usg_pm5,
            AVG(CASE WHEN home_away = 'away' THEN r_usg_pm5 END) AS f_a_usg_pm5
        FROM read_parquet('{PROP_PARQUET}')
        WHERE slate < '{HOLDOUT_DATE}' AND game_id IS NOT NULL
        GROUP BY 1
    """).df()
    print(f"[NBA_ROT] rot={len(rot)}, prop_game(crew_z+vacated_min)={len(prop_game)}", flush=True)
    return rot, prop_game

def extract_ncaab_rotation(con) -> pd.DataFrame:
    df = con.execute(f"""
        WITH per_team_game AS (
            SELECT
                game_id, team_id, game_date,
                SUM(CASE WHEN minutes >= 15 THEN 1 ELSE 0 END) AS n_rot,
                MAX(COALESCE(field_goals_attempted, 0) + 0.44 * COALESCE(free_throws_attempted, 0)) AS top1_usg,
                SUM(COALESCE(field_goals_attempted, 0) + 0.44 * COALESCE(free_throws_attempted, 0)) AS team_usg
            FROM ncaab_player_box
            WHERE game_date >= '2023-10-01' AND game_date < '{HOLDOUT_DATE}' AND minutes IS NOT NULL AND minutes > 0
            GROUP BY 1, 2, 3
        ),
        lagged AS (
            SELECT
                game_id, team_id,
                AVG(n_rot) OVER w5 AS l5_rot,
                AVG(top1_usg / NULLIF(team_usg, 0)) OVER w5 AS l5_star_usg,
                LAG(n_rot, 1) OVER (PARTITION BY team_id ORDER BY game_date, game_id) - AVG(n_rot) OVER w10 AS rot_shock
            FROM per_team_game
            WINDOW
                w5 AS (PARTITION BY team_id ORDER BY game_date, game_id ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
                w10 AS (PARTITION BY team_id ORDER BY game_date, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING)
        )
        SELECT
            CAST(g.game_id AS VARCHAR) AS game_id,
            lh.l5_rot AS f_h_l5_rot, la.l5_rot AS f_a_l5_rot,
            (lh.l5_rot - la.l5_rot) AS f_d_rot,
            lh.l5_star_usg AS f_h_star_usg, la.l5_star_usg AS f_a_star_usg,
            lh.rot_shock AS f_h_rot_shock, la.rot_shock AS f_a_rot_shock
        FROM gold_ncaab_team_features g
        JOIN gold_ncaab_team_features ga ON g.game_id = ga.game_id AND g.is_home = TRUE AND ga.is_home = FALSE
        LEFT JOIN lagged lh ON g.game_id = lh.game_id AND g.team_id = lh.team_id
        LEFT JOIN lagged la ON ga.game_id = la.game_id AND ga.team_id = la.team_id
        WHERE g.is_holdout = FALSE AND g.season >= 2024 AND g.game_date < '{HOLDOUT_DATE}'
    """).df()
    print(f"[NCAAB_ROT] rows={len(df)}", flush=True)
    return df

def merge_oddsapi_by_date_team(df: pd.DataFrame, oa: pd.DataFrame, home_col: str) -> pd.DataFrame:
    df = df.copy()
    df["_gd"] = pd.to_datetime(df["game_date"]).dt.date
    df["_ht"] = norm_team(df[home_col])
    oa = oa.copy()
    oa["_gd"] = pd.to_datetime(oa["game_date"]).dt.date
    oa["_ht"] = norm_team(oa["home_team"])
    oa_cols = [c for c in oa.columns if c.startswith("oa_") or c == "event_id"]

    m0 = df[["_gd", "_ht"]].merge(oa[["_gd", "_ht"] + oa_cols].drop_duplicates(["_gd", "_ht"]), on=["_gd", "_ht"], how="left")
    oa_m1 = oa[["_gd", "_ht"] + oa_cols].copy()
    oa_m1["_gd"] = (pd.to_datetime(oa_m1["_gd"]) - pd.Timedelta(days=1)).dt.date
    m1 = df[["_gd", "_ht"]].merge(oa_m1.drop_duplicates(["_gd", "_ht"]), on=["_gd", "_ht"], how="left")
    for c in oa_cols:
        df[f"f_{c}" if c != "event_id" else "oa_event_id"] = m0[c].combine_first(m1[c]).values
    print(f"  -> Matched OddsAPI steam/sharp features to {df['oa_event_id'].notna().sum()}/{len(df)} games", flush=True)
    return df.drop(columns=["_gd", "_ht"])

def save_r2_society(df: pd.DataFrame, name: str, target_col: str, mkt_p_col: str, era_col: str, sport: str, market: str):
    df = df.dropna(subset=[target_col]).copy()
    assert pd.to_datetime(df["game_date"]).max() < pd.Timestamp(HOLDOUT_DATE), f"HOLDOUT VIOLATION in {name}"
    df["y"] = df[target_col].astype(np.float32)
    df["market_p"] = df[mkt_p_col].fillna(0.5).clip(0.02, 0.98).astype(np.float32) if mkt_p_col in df.columns else np.float32(0.5)
    df["era"] = df[era_col].astype(int)

    ban = {
        "game_id", "oa_event_id", "season", "era", "game_date", "home_team", "away_team",
        "home_team_id", "away_team_id", "home_score", "away_score", "actual_margin", "actual_total",
        "home_win", "y", "y_spread_home", "y_total_over", "y_ml_home", "market_p",
        "home_qb_id", "away_qb_id", "referee", "alt_hit_pos", "alt_hit_neg",
    }
    feat_cols = []
    for c in df.columns:
        if c in ban or not pd.api.types.is_numeric_dtype(df[c]):
            continue
        s = pd.to_numeric(df[c], errors="coerce")
        if s.notna().sum() < max(40, int(0.03 * len(df))):
            continue
        if np.isnan(s.std(skipna=True)) or s.std(skipna=True) < 1e-8:
            continue
        df[c] = s.astype(np.float32)
        feat_cols.append(c)

    keep = ["era", "season", "game_date", "game_id", "y", "market_p", "alt_hit_pos", "alt_hit_neg"]
    for extra in ["oa_event_id", "home_team", "away_team"]:
        if extra in df.columns:
            keep.append(extra)
    keep += feat_cols
    out = df[keep].sort_values(["era", "game_date"]).reset_index(drop=True)
    out.to_parquet(OUT_DIR / f"{name}.parquet", index=False)
    print(f"[EXPORT_R2] {name:18s}: {len(out):6d} rows | {len(feat_cols):3d} feats | {out['era'].nunique():2d} eras | max={pd.to_datetime(out['game_date']).max().date()}", flush=True)
    return {
        "name": name, "sport": sport, "market": market,
        "rows": int(len(out)), "n_features": len(feat_cols), "features": feat_cols,
        "eras": sorted(out["era"].unique().tolist()),
    }

def export_real_oddsapi_alts(con, nba_pit: pd.DataFrame, ncaab_pit: pd.DataFrame, nfl_pit: pd.DataFrame):
    all_alts = []
    for sp, pit in [("nba", nba_pit), ("ncaab", ncaab_pit), ("nfl", nfl_pit)]:
        t = f"oddsapi_{sp}_event_odds"
        alts = con.execute(f"""
            WITH per_book AS (
                SELECT
                    event_id, bookmaker, market, outcome, point,
                    ANY_VALUE(CAST(SUBSTR(commence_time, 1, 10) AS DATE)) AS game_date,
                    ANY_VALUE(home_team) AS home_team,
                    ARG_MAX(price, snapshot_ts) AS close_price
                FROM {t}
                WHERE commence_time < '{HOLDOUT_DATE}'
                  AND snapshot_ts <= commence_time
                  AND market IN ('alternate_spreads', 'alternate_totals')
                  AND price BETWEEN -1150 AND -670
                  AND point IS NOT NULL
                GROUP BY 1,2,3,4,5
            )
            SELECT
                event_id, ANY_VALUE(game_date) AS game_date, ANY_VALUE(home_team) AS home_team,
                market, outcome, point,
                MEDIAN(close_price) AS med_price,
                AVG((-close_price)/(-close_price + 100.0)) AS implied_ask,
                COUNT(DISTINCT bookmaker) AS nbooks
            FROM per_book
            GROUP BY 1,4,5,6
        """).df()
        if len(alts) == 0:
            continue
        ev_map = pit[["oa_event_id", "game_id", "actual_margin", "actual_total"]].dropna(subset=["oa_event_id"]).drop_duplicates("oa_event_id")
        j = alts.merge(ev_map, left_on="event_id", right_on="oa_event_id", how="inner")
        if len(j) == 0:
            continue
        is_sp = j["market"] == "alternate_spreads"
        is_home_out = norm_team(j["outcome"]) == norm_team(j["home_team"])
        is_over = j["outcome"].str.lower() == "over"
        j["side"] = np.where(is_sp, np.where(is_home_out, "pos", "neg"), np.where(is_over, "pos", "neg"))
        sp_res = np.where(is_home_out, j["actual_margin"] + j["point"], -j["actual_margin"] + j["point"])
        tot_res = np.where(is_over, j["actual_total"] - j["point"], j["point"] - j["actual_total"])
        res = np.where(is_sp, sp_res, tot_res)
        keep_mask = np.abs(res) > 1e-6
        j = j[keep_mask].copy()
        j["actual_hit"] = (res[keep_mask] > 0).astype(np.float32)
        j["sport"] = sp.upper()
        j["society"] = np.where(j["market"] == "alternate_spreads", f"{sp.upper()}_SPREAD_R2", f"{sp.upper()}_TOTAL_R2")
        j["dist895"] = np.abs(j["implied_ask"] - 0.895)
        j = j.sort_values("dist895").drop_duplicates(["event_id", "market", "side"])
        j["game_id"] = j["game_id"].astype(str)
        j["player"] = ""
        all_alts.append(j[["sport", "society", "game_id", "event_id", "game_date", "market", "player", "side", "point", "implied_ask", "nbooks", "actual_hit"]])
        print(f"[REAL_ALTS] {sp.upper()} game alts (0.87-0.92): {len(j)} rungs | hit={j['actual_hit'].mean()*100:.2f}% | avg_ask={j['implied_ask'].mean():.3f}", flush=True)

    # NBA player prop alternates (0.87-0.92)
    prop_alts = con.execute(f"""
        WITH per_book AS (
            SELECT
                event_id, bookmaker, market, player, outcome, point,
                ANY_VALUE(CAST(SUBSTR(commence_time, 1, 10) AS DATE)) AS game_date,
                ARG_MAX(price, snapshot_ts) AS close_price
            FROM oddsapi_nba_event_odds
            WHERE commence_time < '{HOLDOUT_DATE}'
              AND snapshot_ts <= commence_time
              AND market IN ('player_points_alternate', 'player_rebounds_alternate', 'player_assists_alternate', 'player_threes_alternate')
              AND price BETWEEN -1150 AND -670
              AND point IS NOT NULL AND player IS NOT NULL
            GROUP BY 1,2,3,4,5,6
        ),
        agg AS (
            SELECT
                event_id, ANY_VALUE(game_date) AS game_date, market, player, outcome, point,
                AVG((-close_price)/(-close_price + 100.0)) AS implied_ask,
                COUNT(DISTINCT bookmaker) AS nbooks
            FROM per_book
            GROUP BY 1,3,4,5,6
        ),
        box AS (
            SELECT
                CAST(game_id AS VARCHAR) AS game_id, game_date, LOWER(TRIM(athlete_display_name)) AS pname,
                points, rebounds, assists, three_point_field_goals_made AS threes
            FROM nba_player_box
            WHERE game_date >= '2024-10-01' AND game_date < '{HOLDOUT_DATE}' AND minutes > 0
        )
        SELECT
            a.event_id, b.game_id, a.game_date, a.market, a.player, a.outcome, a.point, a.implied_ask, a.nbooks,
            CASE a.market
                WHEN 'player_points_alternate' THEN b.points
                WHEN 'player_rebounds_alternate' THEN b.rebounds
                WHEN 'player_assists_alternate' THEN b.assists
                WHEN 'player_threes_alternate' THEN b.threes
            END AS actual_val
        FROM agg a
        JOIN box b ON LOWER(TRIM(a.player)) = b.pname
                  AND (a.game_date = b.game_date OR a.game_date = b.game_date + INTERVAL 1 DAY)
    """).df()
    if len(prop_alts) > 0:
        is_over = prop_alts["outcome"].str.lower() == "over"
        prop_alts["side"] = np.where(is_over, "pos", "neg")
        diff = np.where(is_over, prop_alts["actual_val"] - prop_alts["point"], prop_alts["point"] - prop_alts["actual_val"])
        km = np.abs(diff) > 1e-6
        prop_alts = prop_alts[km].copy()
        prop_alts["actual_hit"] = (diff[km] > 0).astype(np.float32)
        prop_alts["sport"] = "NBA_PROP"
        mkt_map = {
            "player_points_alternate": "NBA_PROP_PTS",
            "player_rebounds_alternate": "NBA_PROP_REB",
            "player_assists_alternate": "NBA_PROP_AST",
            "player_threes_alternate": "NBA_PROP_3PM",
        }
        prop_alts["society"] = prop_alts["market"].map(mkt_map)
        prop_alts["dist895"] = np.abs(prop_alts["implied_ask"] - 0.895)
        prop_alts = prop_alts.sort_values("dist895").drop_duplicates(["event_id", "market", "player", "side"])
        all_alts.append(prop_alts[["sport", "society", "game_id", "event_id", "game_date", "market", "player", "side", "point", "implied_ask", "nbooks", "actual_hit"]])
        print(f"[REAL_ALTS] NBA player prop alts (0.87-0.92): {len(prop_alts)} rungs | hit={prop_alts['actual_hit'].mean()*100:.2f}% | avg_ask={prop_alts['implied_ask'].mean():.3f}", flush=True)

    if all_alts:
        full_alts = pd.concat(all_alts, ignore_index=True)
        full_alts.to_parquet(OUT_DIR / "real_oddsapi_alts.parquet", index=False)
        print(f"[REAL_ALTS] Saved {len(full_alts)} total real 0.87-0.92 OddsAPI alt rungs!", flush=True)

def main():
    con = duckdb.connect(str(LAKE), read_only=True)
    con.execute("PRAGMA memory_limit='3GB'; PRAGMA threads=4;")
    manifest = {}

    # 1. NBA ENRICHED SPREAD & TOTAL
    nba = pd.read_parquet(ML75_DATA / "nba_games_pit.parquet")
    nba = nba[pd.to_datetime(nba["game_date"]) < pd.Timestamp(HOLDOUT_DATE)].copy()
    rot_nba, prop_nba = extract_nba_rotation_and_crew(con)
    oa_nba = extract_oddsapi_game_features(con, "nba")
    nba = nba.merge(rot_nba.drop_duplicates("game_id"), on="game_id", how="left")
    nba = nba.merge(prop_nba.drop_duplicates("game_id"), on="game_id", how="left")
    nba = merge_oddsapi_by_date_team(nba, oa_nba, "home_team")
    nba["f_vacated_diff"] = nba["f_h_vacated_min"] - nba["f_a_vacated_min"]
    nba["f_own_miss_diff"] = nba["f_h_own_miss"] - nba["f_a_own_miss"]
    nba["f_usg_pm5_diff"] = nba["f_h_usg_pm5"] - nba["f_a_usg_pm5"]
    nba["f_l5_vs_l20_net_d"] = nba["net_diff_l5"] - nba["net_diff_l20"]
    nba["alt_hit_pos"] = ((nba["actual_margin"] + nba["home_spread"]) > -14.5).astype(np.float32)
    nba["alt_hit_neg"] = ((nba["actual_margin"] + nba["home_spread"]) < 14.5).astype(np.float32)
    manifest["NBA_SPREAD_R2"] = save_r2_society(nba, "NBA_SPREAD_R2", "y_spread_home", "p_mkt_spread_home", "season", "NBA", "SPREAD")
    nba["alt_hit_pos"] = ((nba["actual_total"] - nba["total_line"]) > -22.5).astype(np.float32)
    nba["alt_hit_neg"] = ((nba["actual_total"] - nba["total_line"]) < 22.5).astype(np.float32)
    manifest["NBA_TOTAL_R2"] = save_r2_society(nba, "NBA_TOTAL_R2", "y_total_over", "p_mkt_total_over", "season", "NBA", "TOTAL")
    del rot_nba, prop_nba, oa_nba; gc.collect()

    # 2. NCAAB ENRICHED SPREAD & TOTAL
    ncaab = pd.read_parquet(ML75_DATA / "ncaab_games_pit.parquet")
    ncaab = ncaab[pd.to_datetime(ncaab["game_date"]) < pd.Timestamp(HOLDOUT_DATE)].copy()
    ncaab["game_id"] = ncaab["game_id"].astype(str)
    rot_nc = extract_ncaab_rotation(con)
    oa_nc = extract_oddsapi_game_features(con, "ncaab")
    ncaab = ncaab.merge(rot_nc.drop_duplicates("game_id"), on="game_id", how="left")
    ncaab = merge_oddsapi_by_date_team(ncaab, oa_nc, "home_team")
    dt_nc = pd.to_datetime(ncaab["game_date"])
    ncaab["half_era"] = ncaab["season"].astype(int) * 2 + np.where(dt_nc.dt.month.isin([2, 3, 4]), 1, 0)
    ncaab["alt_hit_pos"] = ((ncaab["actual_margin"] + ncaab["home_spread"]) > -14.5).astype(np.float32)
    ncaab["alt_hit_neg"] = ((ncaab["actual_margin"] + ncaab["home_spread"]) < 14.5).astype(np.float32)
    manifest["NCAAB_SPREAD_R2"] = save_r2_society(ncaab, "NCAAB_SPREAD_R2", "y_spread_home", "p_mkt_spread_home", "half_era", "NCAAB", "SPREAD")
    ncaab["alt_hit_pos"] = ((ncaab["actual_total"] - ncaab["total_line"]) > -19.5).astype(np.float32)
    ncaab["alt_hit_neg"] = ((ncaab["actual_total"] - ncaab["total_line"]) < 19.5).astype(np.float32)
    manifest["NCAAB_TOTAL_R2"] = save_r2_society(ncaab, "NCAAB_TOTAL_R2", "y_total_over", "p_mkt_total_over", "half_era", "NCAAB", "TOTAL")
    del rot_nc, oa_nc; gc.collect()

    # 3. NFL ENRICHED SPREAD & TOTAL
    nfl = pd.read_parquet(ML75_DATA / "nfl_games_pit.parquet")
    nfl = nfl[pd.to_datetime(nfl["game_date"]) < pd.Timestamp(HOLDOUT_DATE)].copy()
    oa_nfl = extract_oddsapi_game_features(con, "nfl")
    nfl = merge_oddsapi_by_date_team(nfl, oa_nfl, "home_team")
    nfl["f_epa_accel_d"] = (nfl["diff_l4_pass_epa"] + nfl["diff_l4_rush_epa"]) - (nfl["diff_l8_pass_epa"] + nfl["diff_l8_rush_epa"])
    nfl["alt_hit_pos"] = ((nfl["actual_margin"] + nfl["home_spread"]) > -16.5).astype(np.float32)
    nfl["alt_hit_neg"] = ((nfl["actual_margin"] + nfl["home_spread"]) < 16.5).astype(np.float32)
    manifest["NFL_SPREAD_R2"] = save_r2_society(nfl, "NFL_SPREAD_R2", "y_spread_home", "p_mkt_spread_home", "season", "NFL", "SPREAD")
    nfl["alt_hit_pos"] = ((nfl["actual_total"] - nfl["total_line"]) > -16.5).astype(np.float32)
    nfl["alt_hit_neg"] = ((nfl["actual_total"] - nfl["total_line"]) < 16.5).astype(np.float32)
    manifest["NFL_TOTAL_R2"] = save_r2_society(nfl, "NFL_TOTAL_R2", "y_total_over", "p_mkt_total_over", "season", "NFL", "TOTAL")
    del oa_nfl; gc.collect()

    # 4. REAL ODDSAPI 0.87-0.92 ALTS
    export_real_oddsapi_alts(con, nba, ncaab, nfl)

    with open(OUT_DIR / "manifest_r2.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\nRound 2 export complete! {len(manifest)} enriched spread/total societies saved to {OUT_DIR}", flush=True)

if __name__ == "__main__":
    main()
