#!/usr/bin/env python3
"""Consistent read-only SQLite snapshots for the GitHub mirror.

Source DBs are opened strictly read-only (URI ?mode=ro, PRAGMA query_only=ON) and
copied with the sqlite backup API, so live writers are never blocked for long and
nothing is written to the source. Secret-like tables/columns and bank/withdrawal
tables are scrubbed on the COPY only, then the copy is compressed with zstd -3 and
split into parts < 1.9 GB. One DB at a time. Output: $SNAP_OUT (default
/home/box/master-betting-mirror/db_snapshots).
Usage: snapshot_dbs.py [rel_db ...]   (default: priority list)
"""
import os, sys, sqlite3, subprocess, json, shutil, time
from pathlib import Path

SRC = Path("/workspace/master-betting")
BASE = Path("/home/box/master-betting-mirror")
OUT = Path(os.environ.get("SNAP_OUT", str(BASE / "db_snapshots")))
TMP = BASE / "snap_tmp"
OUT.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)
REPORT = BASE / "db_snapshot_report.json"

DBS = [
    "data/master.db",
    "data/odds_hist.db",
    "data/pm.db",
    "data/snapshots.db",
    "data/game_lines.db",
    "research/offfeed_edges/data/offfeed.db",
    "data/edge_watch/news_watch.db",
    "data/live_snipe/shadow/wave16.sqlite3",
    "research/line_movement/clv/cache/ladder.sqlite",
    "data/live_snipe/shadow/ledger.sqlite3",
    "data/dabble_board.db",
    "data/nhl_goalie_pretip.sqlite3",
    "data/raw/gap_capture/supplemental.sqlite3",
    "data/odds_api_historical/checkpoint.sqlite",
    "data/lineups.db",
    "research/agent37_fleet/jobs/afl23_bundle/lineups_snapshot.sqlite",
    "data/predictions/p0_ledger.db",
    "research/firecrawl_sources/fc_credits.db",
    "data/early_season_spreads.sqlite",
    "data/_guardian_backfill/2026-12-23/finals_dec18/game_lines_dec18.db",
    "data/x_news.db",
    "research/issues_bot/events_seed/events_seed_2026-12-10.sqlite",
]

SECRET_COL = ("api_key", "apikey", "secret", "password", "private_key", "cookie", "credential",
              "access_token", "refresh_token", "auth_token")
SECRET_TABLE = ("secret", "credential", "api_key", "apikey", "cookie", "password", "token_store",
                "withdraw", "deposit", "bank")
EXACT_COLS = {"token", "api_key", "apikey", "secret", "password"}

def mem_ok():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1024 / 1024
    return 99

def wait_mem():
    while mem_ok() < 3.0:
        print(f"MemAvailable {mem_ok():.2f} GiB < 3; waiting", flush=True)
        time.sleep(60)

def scrub(dst_path: Path):
    con = sqlite3.connect(dst_path)
    dropped = []
    changed = False
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for t in tables:
        cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]
        tl = t.lower()
        bad_table = any(k in tl for k in SECRET_TABLE)
        bad_cols = [c for c in cols if c.lower() in EXACT_COLS or
                    any(c.lower().endswith("_" + k) or c.lower().startswith(k + "_") for k in SECRET_COL)]
        if bad_table or bad_cols:
            con.execute(f'DROP TABLE IF EXISTS "{t}"')
            dropped.append({"table": t, "columns": bad_cols})
            changed = True
    redacted = []
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for t in tables:
        cols = [(r[1], (r[2] or "").upper()) for r in con.execute(f'PRAGMA table_info("{t}")')]
        for c, typ in cols:
            if typ and not any(k in typ for k in ("TEXT", "CHAR", "CLOB", "JSON")) and typ != "":
                continue
            try:
                n = con.execute(
                    f'''SELECT COUNT(*) FROM "{t}" WHERE typeof("{c}")='text' AND (
                        "{c}" LIKE '%apiKey=%' OR "{c}" LIKE '%api_key=%' OR "{c}" LIKE '%Authorization: Bearer %'
                    )'''
                ).fetchone()[0]
            except sqlite3.Error:
                continue
            if n:
                con.execute(
                    f'''UPDATE "{t}" SET "{c}" = 'REDACTED_SECRET_URL' WHERE typeof("{c}")='text' AND (
                        "{c}" LIKE '%apiKey=%' OR "{c}" LIKE '%api_key=%' OR "{c}" LIKE '%Authorization: Bearer %'
                    )'''
                )
                redacted.append({"table": t, "column": c, "rows": n})
                changed = True
    con.commit()
    if changed:
        con.execute("VACUUM")
    con.close()
    return dropped, redacted

def snapshot(rel: str):
    src = SRC / rel
    if not src.exists():
        return {"path": rel, "status": "missing"}
    if src.stat().st_size == 0:
        return {"path": rel, "status": "empty"}
    wait_mem()
    safe = rel.replace("/", "__")
    snap = TMP / (safe + ".snapshot.sqlite")
    if snap.exists():
        snap.unlink()
    free = shutil.disk_usage(TMP).free
    if free < src.stat().st_size * 2.2 + 5 * 1024**3:
        return {"path": rel, "status": "skipped_disk", "free": free}
    t0 = time.time()
    s = sqlite3.connect(f"file:{src}?mode=ro", uri=True, timeout=60)
    s.execute("PRAGMA query_only=ON")
    d = sqlite3.connect(snap)
    s.backup(d, pages=16384, sleep=0.05)
    d.close()
    s.close()
    dropped, redacted = scrub(snap)
    zpath = TMP / (safe + ".zst")
    if zpath.exists():
        zpath.unlink()
    subprocess.check_call(["nice", "-n", "19", "ionice", "-c3", "zstd", "-3", "-q", "-T2", "-o", str(zpath), str(snap)])
    raw = snap.stat().st_size
    comp = zpath.stat().st_size
    snap.unlink()
    for old in OUT.glob(safe + ".zst*"):
        old.unlink()
    parts = []
    limit = int(1.9 * 1024**3)
    if comp >= limit:
        subprocess.check_call(["split", "-b", "1900M", "-d", "-a", "2", str(zpath), str(OUT / (safe + ".zst.part-"))])
        zpath.unlink()
        parts = sorted(p.name for p in OUT.glob(safe + ".zst.part-*"))
    else:
        shutil.move(str(zpath), str(OUT / zpath.name))
    return {"path": rel, "status": "ok", "snapshot_bytes": raw, "compressed_bytes": comp,
            "parts": parts, "dropped_tables": dropped, "redacted": redacted,
            "seconds": round(time.time() - t0)}

def main():
    todo = sys.argv[1:] or DBS
    prev = {}
    if REPORT.exists():
        prev = {r["path"]: r for r in json.loads(REPORT.read_text())}
    for rel in todo:
        print("snapshot", rel, flush=True)
        try:
            rec = snapshot(rel)
        except Exception as e:
            rec = {"path": rel, "status": "error", "error": f"{type(e).__name__}: {e}"}
        rec["taken_at"] = time.strftime("%Y-%m-%d %H:%M %Z")
        print(json.dumps({k: v for k, v in rec.items() if k != "dropped_tables"} | {"dropped": len(rec.get("dropped_tables", []))}), flush=True)
        prev[rel] = rec
        REPORT.write_text(json.dumps(list(prev.values()), indent=2))
    print("DONE_SNAPSHOTS", flush=True)

if __name__ == "__main__":
    main()
