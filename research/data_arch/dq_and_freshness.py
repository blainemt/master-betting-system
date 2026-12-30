#!/usr/bin/env python3
"""Data Quality, Point-in-Time Zero-Lookahead, Holdout Boundary & Freshness Gate."""
import datetime as dt, json, os, sys
import duckdb

ROOT = "/workspace/master-betting"
CATALOG = f"{ROOT}/data/lake/lake.duckdb"
ALERT_DIR = f"{ROOT}/research/data_arch/alerts"
os.makedirs(ALERT_DIR, exist_ok=True)
JSONL_PATH = f"{ALERT_DIR}/dq_alerts.jsonl"
MD_PATH = f"{ALERT_DIR}/dq_status.md"
NOW_PT = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S PT")
TODAY = dt.date.today()

GOLD_SPECS = [
    ("nba",   "gold_nba_team_features",   "team_id",   "l5_off_rtg",   True),
    ("ncaab", "gold_ncaab_team_features", "team_id",   "l5_off_rtg",   True),
    ("nfl",   "gold_nfl_team_features",   "team_abbr", "l4_margin",    True),
    ("nhl",   "gold_nhl_team_features",   "team_abbr", "l5_xg_pct",    True),
    ("ncaaf", "gold_ncaaf_team_features", "team_id",   "l4_margin",    False),
    ("mlb",   "gold_mlb_team_features",   "team_abbr", "l5_run_diff",  False),
]

def main():
    con = duckdb.connect(CATALOG, read_only=True)
    checks, alerts = [], []
    for sport, tbl, team_col, rolling_col, in_season in GOLD_SPECS:
        rows, s_min, s_max, max_dt = con.execute(
            f"SELECT COUNT(*), MIN(season), MAX(season), MAX(game_date) FROM {tbl}"
        ).fetchone()
        dups = con.execute(
            f"SELECT COUNT(*) - COUNT(DISTINCT (game_id, {team_col})) FROM {tbl}"
        ).fetchone()[0]
        pit_leaks = con.execute(
            f"SELECT COUNT(*) FROM {tbl} WHERE games_played_prior = 0 AND {rolling_col} IS NOT NULL"
        ).fetchone()[0]
        holdout_leaks = con.execute(
            f"SELECT COUNT(*) FROM {tbl} WHERE CAST(game_date AS VARCHAR) BETWEEN '2026-12-28' AND '2027-02-25' AND is_holdout <> 1"
        ).fetchone()[0]
        stale_days = (TODAY - max_dt).days if max_dt else 999
        status, issues = "PASS", []
        if rows == 0: status = "FAIL"; issues.append("EMPTY_TABLE")
        if dups > 0: status = "FAIL"; issues.append(f"DUPLICATES={dups}")
        if pit_leaks > 0: status = "FAIL"; issues.append(f"PIT_LEAK={pit_leaks}")
        if holdout_leaks > 0: status = "FAIL"; issues.append(f"HOLDOUT_TAG_MISSING={holdout_leaks}")
        if in_season and stale_days > 5:
            status = "WARN" if status == "PASS" else status
            issues.append(f"STALE_DAYS={stale_days} (latest={max_dt})")
        rec = {
            "checked_at": NOW_PT, "sport": sport, "table": tbl, "status": status,
            "rows": int(rows), "seasons": f"{s_min}-{s_max}",
            "latest_game_date": str(max_dt), "stale_days": int(stale_days),
            "duplicates": int(dups), "pit_leaks": int(pit_leaks),
            "holdout_leaks": int(holdout_leaks), "issues": issues
        }
        checks.append(rec)
        if status != "PASS": alerts.append(rec)
    with open(JSONL_PATH, "a") as f:
        for a in alerts: f.write(json.dumps(a) + "\n")
    lines = [
        f"# Lakehouse Data Quality & Freshness Status ({NOW_PT})",
        "",
        "| Sport | Table | Status | Rows | Seasons | Latest Date | Dups | PIT Leaks | Holdout Leaks | Notes |",
        "|---|---|---|---:|---|---|---:|---:|---:|---|",
    ]
    for c in checks:
        notes = ", ".join(c["issues"]) or "OK"
        lines.append(f"| {c['sport'].upper()} | {c['table']} | **{c['status']}** | {c['rows']:,} | {c['seasons']} | {c['latest_game_date']} | {c['duplicates']} | {c['pit_leaks']} | {c['holdout_leaks']} | {notes} |")
    with open(MD_PATH, "w") as f: f.write("\n".join(lines) + "\n")
    con.close()
    print("\n".join(lines))
    sys.exit(1 if any(c["status"] == "FAIL" for c in checks) else 0)

if __name__ == "__main__":
    main()