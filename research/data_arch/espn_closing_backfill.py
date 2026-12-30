#!/usr/bin/env python3
"""Multi-sport resumable ESPN core closing-lines backfiller (free).
Supports: nba, ncaaf (and ncaab). Uses SQLite checkpoint + 16 threads.
Writes hive-partitioned ZSTD Parquet:
  data/lake/sport=<sport>/table=closing_lines_espn/season=<YYYY>/part.parquet
Never touches master.db / pm.db / snapshots.db.
Usage: python3 research/data_arch/espn_closing_backfill.py --sport nba --seasons 2024
"""
import argparse, concurrent.futures as cf, datetime as dt, json, os, sqlite3, time, urllib.request
import duckdb, pyarrow as pa, pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
LAKE = f"{ROOT}/data/lake"
HOLDOUT_START = "2026-12-28"
HOLDOUT_END = "2027-02-25"

SPORT_CFG = {
    "nba":   {"espn_sport": "basketball", "espn_league": "nba", "sched_glob": f"{LAKE}/sport=nba/table=schedule/*/*.parquet", "id_col": "id", "date_col": "game_date", "done_filter": "status_type_completed"},
    "ncaaf": {"espn_sport": "football", "espn_league": "college-football", "sched_glob": f"{LAKE}/sport=ncaaf/table=schedule/*/*.parquet", "id_col": "game_id", "date_col": "start_date", "done_filter": "completed"},
    "ncaab": {"espn_sport": "basketball", "espn_league": "mens-college-basketball", "sched_glob": f"{LAKE}/sport=ncaab/table=schedule/*/*.parquet", "id_col": "id", "date_col": "game_date", "done_filter": "status_type_completed"},
}

def num(x):
    try:
        return float(x) if x is not None else None
    except Exception:
        return None

def fetch_one(sport, cfg, row):
    season, gid, gd = row
    url = f"https://sports.core.api.espn.com/v2/sports/{cfg['espn_sport']}/leagues/{cfg['espn_league']}/events/{gid}/competitions/{gid}/odds?limit=25"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode())
            items = data.get("items") or []
            if not items:
                return (gid, season, "none", None)
            rows = []
            for it in items:
                prov = it.get("provider") or {}
                home_o = it.get("homeTeamOdds") or {}
                away_o = it.get("awayTeamOdds") or {}
                spread = num(it.get("spread"))
                total = num(it.get("overUnder"))
                home_ml = num(home_o.get("moneyLine"))
                away_ml = num(away_o.get("moneyLine"))
                home_sp_odds = num(home_o.get("spreadOdds"))
                away_sp_odds = num(away_o.get("spreadOdds"))
                over_odds = num(it.get("overOdds"))
                under_odds = num(it.get("underOdds"))
                if spread is None and total is None and home_ml is None:
                    continue
                rows.append({
                    "game_id": int(gid),
                    "season": int(season),
                    "game_date": str(gd)[:10],
                    "provider_id": str(prov.get("id", "")),
                    "book": str(prov.get("name", "unknown")),
                    "home_spread": spread,
                    "total": total,
                    "home_ml": home_ml,
                    "away_ml": away_ml,
                    "home_spread_odds": home_sp_odds,
                    "away_spread_odds": away_sp_odds,
                    "over_odds": over_odds,
                    "under_odds": under_odds,
                })
            if not rows:
                return (gid, season, "none", None)
            return (gid, season, "ok", json.dumps(rows))
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return (gid, season, "err", None)

def flush_season(sport, season, db):
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    recs = []
    for (payload,) in db.execute("SELECT payload FROM done WHERE season=? AND status='ok' AND payload IS NOT NULL", (season,)):
        for r in json.loads(payload):
            gd = r["game_date"]
            r["is_holdout"] = 1 if (HOLDOUT_START <= gd <= HOLDOUT_END) else 0
            r["ingested_at"] = now_iso
            r["source_id"] = f"espn_core_odds_{sport}"
            recs.append(r)
    if not recs:
        return 0
    out_dir = f"{LAKE}/sport={sport}/table=closing_lines_espn/season={season}"
    os.makedirs(out_dir, exist_ok=True)
    out_path = f"{out_dir}/part.parquet"
    tbl = pa.Table.from_pylist(recs)
    pq.write_table(tbl, out_path + ".tmp", compression="zstd")
    os.replace(out_path + ".tmp", out_path)
    return len(recs)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", required=True, choices=list(SPORT_CFG.keys()))
    ap.add_argument("--seasons", required=True, help="Comma-separated or range like 2014-2024")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--max-games", type=int, default=0, help="Optional cap for quick runs")
    args = ap.parse_args()

    seasons = []
    for part in args.seasons.split(","):
        if "-" in part:
            a, b = map(int, part.split("-"))
            seasons.extend(range(a, b + 1))
        else:
            seasons.append(int(part))

    cfg = SPORT_CFG[args.sport]
    ckpt = f"{LAKE}/_raw/{args.sport}_espn_odds_ckpt.sqlite"
    os.makedirs(os.path.dirname(ckpt), exist_ok=True)
    db = sqlite3.connect(ckpt, timeout=30)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS done(game_id INTEGER PRIMARY KEY, season INTEGER, status TEXT, payload TEXT)")
    db.commit()

    con = duckdb.connect()
    s_list = ",".join(map(str, seasons))
    games = con.execute(f"""
        SELECT DISTINCT CAST(season AS INTEGER), CAST({cfg['id_col']} AS BIGINT), CAST({cfg['date_col']} AS VARCHAR)
        FROM read_parquet('{cfg['sched_glob']}', union_by_name=true)
        WHERE CAST(season AS INTEGER) IN ({s_list})
          AND {cfg['done_filter']}
          AND {cfg['id_col']} IS NOT NULL
    """).fetchall()

    done_ids = {r[0] for r in db.execute("SELECT game_id FROM done WHERE status IN ('ok','none')")}
    todo = [g for g in games if g[1] not in done_ids]
    if args.max_games > 0:
        todo = todo[:args.max_games]
    print(f"[{args.sport}] seasons={seasons} total_games={len(games)} todo={len(todo)}", flush=True)

    t0 = time.time()
    batch = []
    ok_cnt = 0
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for i, res in enumerate(ex.map(lambda g: fetch_one(args.sport, cfg, g), todo), 1):
            batch.append(res)
            if res[2] == "ok":
                ok_cnt += 1
            if len(batch) >= 100:
                db.executemany("INSERT OR REPLACE INTO done VALUES (?,?,?,?)", batch)
                db.commit()
                batch.clear()
                if i % 500 == 0:
                    print(f"  [{args.sport}] {i}/{len(todo)} ok={ok_cnt} ({i/(time.time()-t0):.1f}/s)", flush=True)
    if batch:
        db.executemany("INSERT OR REPLACE INTO done VALUES (?,?,?,?)", batch)
        db.commit()

    total_rows = 0
    for s in sorted(set(seasons)):
        n = flush_season(args.sport, s, db)
        total_rows += n
        print(f"  flushed {args.sport} season={s}: {n:,} book-line rows", flush=True)
    print(f"[{args.sport}] DONE in {time.time()-t0:.1f}s | {total_rows:,} total book-line rows", flush=True)

if __name__ == "__main__":
    main()
