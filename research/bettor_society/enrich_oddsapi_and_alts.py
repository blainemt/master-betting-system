#!/usr/bin/env python3
"""
Properly join OddsAPI full team names to NBA/NCAAB/NFL PIT abbreviations/names
and export:
  1. OddsAPI steam + sharp-vs-soft features merged into data_r2/{NBA,NCAAB,NFL}_{SPREAD,TOTAL}_R2.parquet
  2. Real OddsAPI 0.87-0.92 alternate_spreads & alternate_totals + NBA player_*_alternate in data_r2/real_oddsapi_alts.parquet
"""
import json, re
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
LAKE = ROOT / "data/lake/lake.duckdb"
ML75_DATA = ROOT / "research/main_line_75/datasets"
OUT_DIR = ROOT / "research/bettor_society/data_r2"
HOLDOUT_DATE = "2026-12-28"
SHARP_BOOKS = ("pinnacle", "lowvig", "matchbook", "betonlineag", "bookmaker", "circa")
SOFT_BOOKS = ("draftkings", "fanduel", "betmgm", "bovada", "betrivers", "williamhill_us", "espnbet")

NFL_ABBR_TO_FULL = {
    "ARI": "arizona cardinals", "ATL": "atlanta falcons", "BAL": "baltimore ravens",
    "BUF": "buffalo bills", "CAR": "carolina panthers", "CHI": "chicago bears",
    "CIN": "cincinnati bengals", "CLE": "cleveland browns", "DAL": "dallas cowboys",
    "DEN": "denver broncos", "DET": "detroit lions", "GB": "green bay packers",
    "HOU": "houston texans", "IND": "indianapolis colts", "JAX": "jacksonville jaguars",
    "JAC": "jacksonville jaguars", "KC": "kansas city chiefs", "LA": "los angeles rams",
    "LAR": "los angeles rams", "LAC": "los angeles chargers", "LV": "las vegas raiders",
    "OAK": "oakland raiders", "MIA": "miami dolphins", "MIN": "minnesota vikings",
    "NE": "new england patriots", "NO": "new orleans saints", "NYG": "new york giants",
    "NYJ": "new york jets", "PHI": "philadelphia eagles", "PIT": "pittsburgh steelers",
    "SEA": "seattle seahawks", "SF": "san francisco 49ers", "TB": "tampa bay buccaneers",
    "TEN": "tennessee titans", "WAS": "washington commanders", "WSH": "washington commanders",
}

NBA_ABBR_TO_FULL = {
    "ATL": "atlanta hawks", "BOS": "boston celtics", "BKN": "brooklyn nets", "BRK": "brooklyn nets",
    "CHA": "charlotte hornets", "CHI": "chicago bulls", "CLE": "cleveland cavaliers",
    "DAL": "dallas mavericks", "DEN": "denver nuggets", "DET": "detroit pistons",
    "GS": "golden state warriors", "GSW": "golden state warriors", "HOU": "houston rockets",
    "IND": "indiana pacers", "LAC": "los angeles clippers", "LAL": "los angeles lakers",
    "MEM": "memphis grizzlies", "MIA": "miami heat", "MIL": "milwaukee bucks",
    "MIN": "minnesota timberwolves", "NO": "new orleans pelicans", "NOP": "new orleans pelicans",
    "NY": "new york knicks", "NYK": "new york knicks", "OKC": "oklahoma city thunder",
    "ORL": "orlando magic", "PHI": "philadelphia 76ers", "PHX": "phoenix suns",
    "POR": "portland trail blazers", "SAC": "sacramento kings", "SA": "san antonio spurs",
    "SAS": "san antonio spurs", "TOR": "toronto raptors", "UTA": "utah jazz", "UTAH": "utah jazz",
    "WAS": "washington wizards", "WSH": "washington wizards",
}

def norm_str(s: pd.Series) -> pd.Series:
    return (
        s.astype(str).str.lower()
        .str.replace(r"[^a-z0-9 ]", "", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

def extract_oa(con, sport: str) -> pd.DataFrame:
    t = f"oddsapi_{sport}_game_snapshots"
    sharp_sql = ",".join(f"'{b}'" for b in SHARP_BOOKS)
    soft_sql = ",".join(f"'{b}'" for b in SOFT_BOOKS)
    return con.execute(f"""
        WITH per_book AS (
            SELECT
                event_id,
                ANY_VALUE(CAST(SUBSTR(commence_time, 1, 10) AS DATE)) AS game_date,
                ANY_VALUE(home_team) AS home_team,
                ANY_VALUE(away_team) AS away_team,
                bookmaker, market,
                ARG_MIN(point, snapshot_ts) AS open_pt,
                ARG_MAX(point, snapshot_ts) AS close_pt,
                ARG_MIN(CASE WHEN price < 0 THEN (-price)/(-price + 100.0) ELSE 100.0/(price + 100.0) END, snapshot_ts) AS open_p,
                ARG_MAX(CASE WHEN price < 0 THEN (-price)/(-price + 100.0) ELSE 100.0/(price + 100.0) END, snapshot_ts) AS close_p,
                COUNT(*) AS n_snaps
            FROM {t}
            WHERE commence_time < '{HOLDOUT_DATE}' AND snapshot_ts <= commence_time AND price IS NOT NULL
              AND ((market = 'spreads' AND outcome = home_team)
                OR (market = 'totals' AND LOWER(outcome) = 'over')
                OR (market = 'h2h' AND outcome = home_team))
            GROUP BY 1, 5, 6
        )
        SELECT
            event_id, ANY_VALUE(game_date) AS game_date,
            ANY_VALUE(home_team) AS home_team, ANY_VALUE(away_team) AS away_team,
            MEDIAN(CASE WHEN market='spreads' THEN close_pt END) AS oa_close_spread,
            STDDEV(CASE WHEN market='spreads' THEN close_pt END) AS oa_spread_std,
            AVG(CASE WHEN market='spreads' AND bookmaker IN ({sharp_sql}) THEN close_pt END) -
            AVG(CASE WHEN market='spreads' AND bookmaker IN ({soft_sql}) THEN close_pt END) AS oa_sharp_minus_soft_spread,
            AVG(CASE WHEN market='spreads' AND bookmaker IN ({sharp_sql}) THEN close_p END) -
            AVG(CASE WHEN market='spreads' AND bookmaker IN ({soft_sql}) THEN close_p END) AS oa_sharp_minus_soft_sp_p,
            AVG(CASE WHEN market='spreads' THEN close_p END) - MEDIAN(CASE WHEN market='spreads' THEN close_p END) AS oa_sp_p_skew,
            MEDIAN(CASE WHEN market='spreads' THEN close_pt END) - MEDIAN(CASE WHEN market='spreads' THEN open_pt END) AS oa_spread_steam,
            COUNT(DISTINCT CASE WHEN market='spreads' THEN bookmaker END) AS oa_nbooks_sp,
            MEDIAN(CASE WHEN market='totals' THEN close_pt END) AS oa_close_total,
            STDDEV(CASE WHEN market='totals' THEN close_pt END) AS oa_total_std,
            AVG(CASE WHEN market='totals' AND bookmaker IN ({sharp_sql}) THEN close_pt END) -
            AVG(CASE WHEN market='totals' AND bookmaker IN ({soft_sql}) THEN close_pt END) AS oa_sharp_minus_soft_total,
            AVG(CASE WHEN market='totals' AND bookmaker IN ({sharp_sql}) THEN close_p END) -
            AVG(CASE WHEN market='totals' AND bookmaker IN ({soft_sql}) THEN close_p END) AS oa_sharp_minus_soft_tot_p,
            AVG(CASE WHEN market='totals' THEN close_p END) - MEDIAN(CASE WHEN market='totals' THEN close_p END) AS oa_tot_p_skew,
            MEDIAN(CASE WHEN market='totals' THEN close_pt END) - MEDIAN(CASE WHEN market='totals' THEN open_pt END) AS oa_total_steam,
            AVG(CASE WHEN market='h2h' THEN close_p END) - AVG(CASE WHEN market='h2h' THEN open_p END) AS oa_ml_steam
        FROM per_book GROUP BY 1
    """).df()

def attach_oa(df: pd.DataFrame, oa: pd.DataFrame, key_series: pd.Series, oa_key_series: pd.Series) -> pd.DataFrame:
    df = df.copy()
    df["_gd"] = pd.to_datetime(df["game_date"]).dt.date
    df["_k"] = key_series.values
    oa = oa.copy()
    oa["_gd"] = pd.to_datetime(oa["game_date"]).dt.date
    oa["_k"] = oa_key_series.values
    oa_cols = [c for c in oa.columns if c.startswith("oa_") or c == "event_id"]

    # Match exact date, -1 day (UTC shift), +1 day
    m0 = df[["_gd", "_k"]].merge(oa[["_gd", "_k"] + oa_cols].drop_duplicates(["_gd", "_k"]), on=["_gd", "_k"], how="left")
    oa_m1 = oa[["_gd", "_k"] + oa_cols].copy()
    oa_m1["_gd"] = (pd.to_datetime(oa_m1["_gd"]) - pd.Timedelta(days=1)).dt.date
    m1 = df[["_gd", "_k"]].merge(oa_m1.drop_duplicates(["_gd", "_k"]), on=["_gd", "_k"], how="left")
    for c in oa_cols:
        col_name = "oa_event_id" if c == "event_id" else f"f_{c}"
        vals = m0[c].combine_first(m1[c]).values
        df[col_name] = vals if c == "event_id" else pd.to_numeric(vals, errors="coerce").astype(np.float32)
    matched = df["oa_event_id"].notna().sum()
    print(f"  Matched {matched}/{len(df)} rows to OddsAPI!", flush=True)
    return df.drop(columns=["_gd", "_k"])

def main():
    con = duckdb.connect(str(LAKE), read_only=True)
    con.execute("PRAGMA memory_limit='3GB'; PRAGMA threads=4;")

    with open(OUT_DIR / "manifest_r2.json") as f:
        manifest = json.load(f)

    # Load existing prop alts if already saved
    existing_alts = []
    alt_path = OUT_DIR / "real_oddsapi_alts.parquet"
    if alt_path.exists():
        prev = pd.read_parquet(alt_path)
        prev_props = prev[prev["sport"] == "NBA_PROP"]
        if len(prev_props):
            existing_alts.append(prev_props)

    # Map helpers per sport
    # NCAAB: get team_id -> full display name from gold_ncaab_team_features
    nc_names = con.execute("SELECT DISTINCT CAST(game_id AS VARCHAR) AS game_id, team_name FROM silver_ncaab_team_games WHERE is_home=TRUE AND season>=2024").df()
    nc_gid_to_name = dict(zip(nc_names["game_id"], norm_str(nc_names["team_name"])))

    sport_configs = [
        ("nba", "NBA", ["NBA_SPREAD_R2", "NBA_TOTAL_R2"]),
        ("ncaab", "NCAAB", ["NCAAB_SPREAD_R2", "NCAAB_TOTAL_R2"]),
        ("nfl", "NFL", ["NFL_SPREAD_R2", "NFL_TOTAL_R2"]),
    ]

    for sp, sp_up, socs in sport_configs:
        print(f"=== Processing {sp_up} OddsAPI steam/sharp + real 0.87-0.92 alts ===", flush=True)
        oa = extract_oa(con, sp)
        oa_k = norm_str(oa["home_team"])
        if sp == "ncaab":
            # Use first 2 words for college teams (e.g. 'duke blue devils' -> 'duke blue', or full norm)
            oa_k = oa_k.str.split().str[:2].str.join(" ")

        pit = pd.read_parquet(ML75_DATA / f"{sp}_games_pit.parquet")
        pit = pit[pd.to_datetime(pit["game_date"]) < pd.Timestamp(HOLDOUT_DATE)].copy()
        pit["game_id"] = pit["game_id"].astype(str)

        if sp == "nba":
            k_pit = pit["home_team"].str.upper().map(NBA_ABBR_TO_FULL).fillna(norm_str(pit["home_team"]))
        elif sp == "nfl":
            k_pit = pit["home_team"].str.upper().map(NFL_ABBR_TO_FULL).fillna(norm_str(pit["home_team"]))
        else:
            k_pit = pit["game_id"].map(nc_gid_to_name).fillna(norm_str(pit["home_team"])).str.split().str[:2].str.join(" ")

        pit_oa = attach_oa(pit[["game_id", "game_date", "actual_margin", "actual_total", "home_team"]], oa, k_pit, oa_k)

        # Update both SPREAD_R2 and TOTAL_R2 parquets + manifest
        oa_feat_cols = [c for c in pit_oa.columns if c.startswith("f_oa_")]
        for sname in socs:
            p = OUT_DIR / f"{sname}.parquet"
            df = pd.read_parquet(p)
            df["game_id"] = df["game_id"].astype(str)
            # Drop old oa cols if present
            drop_old = [c for c in df.columns if c.startswith("f_oa_") or c == "oa_event_id"]
            if drop_old:
                df = df.drop(columns=drop_old)
            df = df.merge(pit_oa[["game_id", "oa_event_id"] + oa_feat_cols].drop_duplicates("game_id"), on="game_id", how="left")
            # Keep valid numeric oa features
            valid_new = []
            for c in oa_feat_cols:
                if df[c].notna().sum() >= 50 and df[c].std(skipna=True) > 1e-8:
                    valid_new.append(c)
                else:
                    df = df.drop(columns=[c])
            df.to_parquet(p, index=False)
            feats = [c for c in manifest[sname]["features"] if not c.startswith("f_oa_")] + valid_new
            manifest[sname]["features"] = feats
            manifest[sname]["n_features"] = len(feats)
            print(f"  Updated {sname}: {len(feats)} total feats (+{len(valid_new)} OddsAPI steam/sharp)", flush=True)

        # Now export REAL OddsAPI 0.87-0.92 alternate_spreads & alternate_totals!
        alts = con.execute(f"""
            WITH per_book AS (
                SELECT
                    event_id, bookmaker, market, outcome, point,
                    ANY_VALUE(CAST(SUBSTR(commence_time, 1, 10) AS DATE)) AS game_date,
                    ANY_VALUE(home_team) AS home_team,
                    ARG_MAX(price, snapshot_ts) AS close_price
                FROM oddsapi_{sp}_event_odds
                WHERE commence_time < '{HOLDOUT_DATE}' AND snapshot_ts <= commence_time
                  AND market IN ('alternate_spreads', 'alternate_totals')
                  AND price BETWEEN -1150 AND -670 AND point IS NOT NULL
                GROUP BY 1,2,3,4,5
            )
            SELECT
                event_id, ANY_VALUE(game_date) AS game_date, ANY_VALUE(home_team) AS home_team,
                market, outcome, point,
                AVG((-close_price)/(-close_price + 100.0)) AS implied_ask,
                COUNT(DISTINCT bookmaker) AS nbooks
            FROM per_book GROUP BY 1,4,5,6
        """).df()
        ev_map = pit_oa[["oa_event_id", "game_id", "actual_margin", "actual_total"]].dropna(subset=["oa_event_id"]).drop_duplicates("oa_event_id")
        j = alts.merge(ev_map, left_on="event_id", right_on="oa_event_id", how="inner")
        if len(j) > 0:
            is_sp = j["market"] == "alternate_spreads"
            is_home_out = norm_str(j["outcome"]) == norm_str(j["home_team"])
            is_over = j["outcome"].str.lower() == "over"
            j["side"] = np.where(is_sp, np.where(is_home_out, "pos", "neg"), np.where(is_over, "pos", "neg"))
            sp_res = np.where(is_home_out, j["actual_margin"] + j["point"], -j["actual_margin"] + j["point"])
            tot_res = np.where(is_over, j["actual_total"] - j["point"], j["point"] - j["actual_total"])
            res = np.where(is_sp, sp_res, tot_res)
            km = np.abs(res) > 1e-6
            j = j[km].copy()
            j["actual_hit"] = (res[km] > 0).astype(np.float32)
            j["sport"] = sp_up
            j["society"] = np.where(j["market"] == "alternate_spreads", f"{sp_up}_SPREAD_R2", f"{sp_up}_TOTAL_R2")
            j["dist895"] = np.abs(j["implied_ask"] - 0.895)
            j = j.sort_values("dist895").drop_duplicates(["event_id", "market", "side"])
            j["player"] = ""
            existing_alts.append(j[["sport", "society", "game_id", "event_id", "game_date", "market", "player", "side", "point", "implied_ask", "nbooks", "actual_hit"]])
            print(f"  [REAL_ALTS] {sp_up} 0.87-0.92 game alts: {len(j)} canonical rungs | base hit={j['actual_hit'].mean()*100:.2f}% | avg ask={j['implied_ask'].mean():.3f}", flush=True)

    with open(OUT_DIR / "manifest_r2.json", "w") as f:
        json.dump(manifest, f, indent=2)

    if existing_alts:
        full = pd.concat(existing_alts, ignore_index=True)
        full.to_parquet(alt_path, index=False)
        print(f"\nSAVED {len(full)} TOTAL REAL 0.87-0.92 ODDSAPI ALT RUNGS to {alt_path}!", flush=True)

if __name__ == "__main__":
    main()
