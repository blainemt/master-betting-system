#!/usr/bin/env python3
"""Multi-season free bulk ingest into data/lake/ (Bronze layer).
Sports strictly separate: NBA, NCAAB, NFL, NHL, NCAAF, MLB.
Holdout window 2026-12-28..2027-02-25 is tagged is_holdout=1 (never opened for training).
Never writes master.db / pm.db / snapshots.db.
"""
import os, sys, json, time, hashlib, urllib.request, datetime as dt
import duckdb, pyarrow as pa, pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
LAKE = f"{ROOT}/data/lake"
RAW = f"{LAKE}/_raw"
os.makedirs(RAW, exist_ok=True)
REFRESH = "--refresh" in sys.argv
HOLDOUT_START = "2026-12-28"
HOLDOUT_END = "2027-02-25"
NOW_ISO = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def download(url, dest, timeout=120):
    if os.path.exists(dest) and os.path.getsize(dest) > 0 and not REFRESH:
        return True
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".tmp"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
                if r.status != 200:
                    continue
                while True:
                    chunk = r.read(1 << 18)
                    if not chunk:
                        break
                    f.write(chunk)
            if os.path.getsize(tmp) > 0:
                os.replace(tmp, dest)
                return True
        except Exception as e:
            if attempt == 2:
                if os.path.exists(tmp):
                    os.remove(tmp)
                return False
            time.sleep(1.5 * (attempt + 1))
    return False

def write_partition(sport, table, season, sql_query, con, source_url):
    out_dir = f"{LAKE}/sport={sport}/table={table}/season={season}"
    os.makedirs(out_dir, exist_ok=True)
    out_path = f"{out_dir}/part.parquet"
    tmp_path = out_path + ".tmp"
    con.execute(f"COPY ({sql_query}) TO '{tmp_path}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    cnt = con.execute(f"SELECT COUNT(*) FROM read_parquet('{tmp_path}')").fetchone()[0]
    if cnt == 0:
        os.remove(tmp_path)
        return None
    os.replace(tmp_path, out_path)
    return {
        "sport": sport, "table": table, "season": int(season),
        "rows": int(cnt), "bytes": os.path.getsize(out_path),
        "sha256": sha256_file(out_path), "source": source_url,
        "ingested_at": NOW_ISO, "path": out_path
    }

def main():
    con = duckdb.connect()
    results = []

    # 1. NBA team_box (2003-2027) from SportsDataverse
    print("[1/4] Ingesting NBA team_box (2003-2027)...", flush=True)
    nba_ok = 0
    for y in range(2003, 2028):
        out_path = f"{LAKE}/sport=nba/table=team_box/season={y}/part.parquet"
        if os.path.exists(out_path) and not REFRESH:
            nba_ok += 1
            continue
        url = f"https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_team_boxscores/team_box_{y}.parquet"
        raw = f"{RAW}/nba_team_box_{y}.parquet"
        if download(url, raw, timeout=60):
            q = f"""
                SELECT *,
                    CAST(game_date AS VARCHAR) AS _gd,
                    CASE WHEN CAST(game_date AS VARCHAR) >= '{HOLDOUT_START}' AND CAST(game_date AS VARCHAR) <= '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout,
                    '{NOW_ISO}' AS ingested_at,
                    'sdv_espn_nba_team_box' AS source_id
                FROM read_parquet('{raw}')
            """
            meta = write_partition("nba", "team_box", y, q, con, url)
            if meta:
                results.append(meta)
                nba_ok += 1
            os.remove(raw)
    print(f"  NBA team_box seasons ready: {nba_ok}", flush=True)

    # 2. NCAAB team_box (2003-2027) from SportsDataverse
    print("[2/4] Ingesting NCAAB team_box (2003-2027)...", flush=True)
    ncaab_ok = 0
    for y in range(2003, 2028):
        out_path = f"{LAKE}/sport=ncaab/table=team_box/season={y}/part.parquet"
        if os.path.exists(out_path) and not REFRESH:
            ncaab_ok += 1
            continue
        url = f"https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_mens_college_basketball_team_boxscores/team_box_{y}.parquet"
        raw = f"{RAW}/ncaab_team_box_{y}.parquet"
        if download(url, raw, timeout=60):
            q = f"""
                SELECT *,
                    CASE WHEN CAST(game_date AS VARCHAR) >= '{HOLDOUT_START}' AND CAST(game_date AS VARCHAR) <= '{HOLDOUT_END}' THEN 1 ELSE 0 END AS is_holdout,
                    '{NOW_ISO}' AS ingested_at,
                    'sdv_espn_ncaab_team_box' AS source_id
                FROM read_parquet('{raw}')
            """
            meta = write_partition("ncaab", "team_box", y, q, con, url)
            if meta:
                results.append(meta)
                ncaab_ok += 1
            os.remove(raw)
    print(f"  NCAAB team_box seasons ready: {ncaab_ok}", flush=True)

    # 3. NFL nflverse player_stats (1999-2025) & stats_team_week (1999-2026)
    print("[3/4] Ingesting NFL nflverse player_stats_epa & team_stats_week...", flush=True)
    pstats_url = "https://github.com/nflverse/nflverse-data/releases/download/player_stats/player_stats.parquet"
    pstats_raw = f"{RAW}/nflverse_player_stats.parquet"
    if download(pstats_url, pstats_raw, timeout=120):
        seasons = [r[0] for r in con.execute(f"SELECT DISTINCT CAST(season AS INTEGER) FROM read_parquet('{pstats_raw}') WHERE season IS NOT NULL ORDER BY 1").fetchall()]
        for y in seasons:
            out_path = f"{LAKE}/sport=nfl/table=player_stats_epa/season={y}/part.parquet"
            if os.path.exists(out_path) and not REFRESH:
                continue
            q = f"""
                SELECT *,
                    CASE WHEN CAST(season AS INTEGER) >= 2026 AND CAST(week AS INTEGER) >= 17 THEN 1 ELSE 0 END AS is_holdout,
                    '{NOW_ISO}' AS ingested_at,
                    'nflverse_player_stats' AS source_id
                FROM read_parquet('{pstats_raw}')
                WHERE CAST(season AS INTEGER) = {y}
            """
            meta = write_partition("nfl", "player_stats_epa", y, q, con, pstats_url)
            if meta:
                results.append(meta)
        os.remove(pstats_raw)
        print(f"  NFL player_stats_epa seasons: {min(seasons)}-{max(seasons)} ({len(seasons)} seasons)", flush=True)

    tstats_ok = 0
    for y in range(1999, 2027):
        out_path = f"{LAKE}/sport=nfl/table=team_stats_week/season={y}/part.parquet"
        if os.path.exists(out_path) and not REFRESH:
            tstats_ok += 1
            continue
        url = f"https://github.com/nflverse/nflverse-data/releases/download/stats_team/stats_team_week_{y}.parquet"
        raw = f"{RAW}/nfl_team_stats_{y}.parquet"
        if download(url, raw, timeout=60):
            q = f"""
                SELECT *,
                    CASE WHEN CAST(season AS INTEGER) >= 2026 AND CAST(week AS INTEGER) >= 17 THEN 1 ELSE 0 END AS is_holdout,
                    '{NOW_ISO}' AS ingested_at,
                    'nflverse_team_stats_week' AS source_id
                FROM read_parquet('{raw}')
            """
            meta = write_partition("nfl", "team_stats_week", y, q, con, url)
            if meta:
                results.append(meta)
                tstats_ok += 1
            os.remove(raw)
    print(f"  NFL team_stats_week seasons ready: {tstats_ok}", flush=True)

    # 4. NHL MoneyPuck game-by-game team stats (2008-2026)
    print("[4/4] Ingesting NHL MoneyPuck game-by-game team stats (2008-2026)...", flush=True)
    mp_url = "https://moneypuck.com/moneypuck/playerData/careers/gameByGame/all_teams.csv"
    mp_raw = f"{RAW}/moneypuck_all_teams.csv"
    if download(mp_url, mp_raw, timeout=180):
        # Filter to situation='all' and '5on5' to keep disk compact while preserving all analytical signal
        seasons = [r[0] for r in con.execute(f"SELECT DISTINCT CAST(season AS INTEGER) FROM read_csv_auto('{mp_raw}', ignore_errors=true) WHERE season IS NOT NULL ORDER BY 1").fetchall()]
        for y in seasons:
            out_path = f"{LAKE}/sport=nhl/table=moneypuck_games/season={y}/part.parquet"
            if os.path.exists(out_path) and not REFRESH:
                continue
            q = f"""
                SELECT *,
                    CASE WHEN CAST(gameDate AS VARCHAR) >= '20261228' AND CAST(gameDate AS VARCHAR) <= '20270225' THEN 1 ELSE 0 END AS is_holdout,
                    '{NOW_ISO}' AS ingested_at,
                    'moneypuck_all_teams' AS source_id
                FROM read_csv_auto('{mp_raw}', ignore_errors=true)
                WHERE CAST(season AS INTEGER) = {y}
                  AND situation IN ('all', '5on5')
            """
            meta = write_partition("nhl", "moneypuck_games", y, q, con, mp_url)
            if meta:
                results.append(meta)
        os.remove(mp_raw)
        print(f"  NHL moneypuck_games seasons: {min(seasons)}-{max(seasons)} ({len(seasons)} seasons)", flush=True)

    summary_path = f"{LAKE}/_multiseason_ingest_last.json"
    with open(summary_path, "w") as f:
        json.dump({"ingested_at": NOW_ISO, "partitions_written": len(results), "rows_written": sum(r["rows"] for r in results), "partitions": results}, f, indent=2)
    print(f"DONE: {len(results)} partitions, {sum(r['rows'] for r in results):,} rows written.", flush=True)

if __name__ == "__main__":
    main()
