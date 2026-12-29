#!/usr/bin/env python3
"""FBQ-822 v3: coverage audit for the BUM-style MLB umpire-skill study.

Lightweight, read-only. Verifies whether the dual-baseline inputs required by the
gate exist (MLB real-vig consensus for F1/F2; MLB Dec-2026 Kalshi quotes joined to
results for F3). Does not run the BUM rebuild (already done by prior FBQ-822 runs,
see fbq822_work/). Writes only into research/freebuff_runs/.

SQLite is opened only with mode=ro. No secrets or env vars are read.
"""
import collections
import glob
import json
import os
import sqlite3

import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/freebuff_runs")
OUT_STEM = "fbq822_reddit_bum_umpire_skill_mlb_v3"


def fs_parlay_mlb_audit():
    path = os.path.join(OUT_DIR, "fs_parlay_legs.parquet")
    t = pq.read_table(path, columns=["sport", "season", "price_source"])
    sports = collections.Counter(t["sport"].to_pylist())
    mlb = t.filter(pc.equal(pc.utf8_lower(t["sport"]), "mlb"))
    return {
        "rows_total": t.num_rows,
        "sports": dict(sports),
        "mlb_rows": mlb.num_rows,
        "mlb_price_sources": dict(collections.Counter(mlb["price_source"].to_pylist())),
    }


def quote_log_mlb_audit():
    man = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/manifest.jsonl")
    n = 0
    sport_presence = collections.Counter()
    with open(man) as f:
        for line in f:
            r = json.loads(line)
            n += 1
            for k in (r.get("rows_by_sport") or {}):
                sport_presence[k] += 1
    return {"snapshots": n, "sport_presence": dict(sport_presence)}


def odds_hist_audit():
    con = sqlite3.connect("file:" + os.path.join(ROOT, "data/odds_hist.db") + "?mode=ro", uri=True)
    try:
        ev = dict(con.execute("select sport, count(*) from events group by sport").fetchall())
        pl = dict(con.execute("select sport, count(*) from prop_lines group by sport").fetchall())
    finally:
        con.close()
    return {"events_by_sport": ev, "prop_lines_by_sport": pl}


def odds_api_audit():
    base = os.path.join(ROOT, "data/odds_api_historical/event_odds")
    sports = sorted(os.path.basename(p).split("=", 1)[1] for p in glob.glob(os.path.join(base, "sport=*")))
    return {"sport_dirs": sports, "mlb_dir_present": "mlb" in sports}


def takes_inventory():
    out = {}
    for season in (2023, 2024, 2025, 2026):
        p = os.path.join(OUT_DIR, "fbq822_work", f"takes_{season}.parquet")
        if os.path.exists(p):
            out[str(season)] = pq.ParquetFile(p).metadata.num_rows
    return out


def main():
    audit = {
        "fbq_id": "FBQ-822",
        "variant": "v3_coverage_audit",
        "fs_parlay_legs": fs_parlay_mlb_audit(),
        "quote_time_log": quote_log_mlb_audit(),
        "odds_hist_db_ro": odds_hist_audit(),
        "odds_api_historical": odds_api_audit(),
        "pitch_level_taken_rows_prior_rebuild": takes_inventory(),
    }
    fs = audit["fs_parlay_legs"]
    qt = audit["quote_time_log"]
    f1f2_ok = fs["mlb_rows"] > 0 and audit["odds_api_historical"]["mlb_dir_present"]
    f3_ok = qt["sport_presence"].get("MLB", 0) > 0
    audit["gates"] = {
        "F1_F2_real_vig_mlb_baseline_available": bool(f1f2_ok),
        "F3_dec2026_mlb_kalshi_panel_available": bool(f3_ok),
        "dual_baseline_possible": bool(f1f2_ok and f3_ok),
    }
    audit["verdict"] = "INCONCLUSIVE" if not audit["gates"]["dual_baseline_possible"] else "PENDING_REBUILD"
    audit["preds_rows"] = 0
    json_path = os.path.join(OUT_DIR, OUT_STEM + ".json")
    with open(json_path, "w") as f:
        json.dump(audit, f, indent=2, sort_keys=True)
    print(json.dumps({"verdict": audit["verdict"], "gates": audit["gates"]}, indent=2))


if __name__ == "__main__":
    main()
