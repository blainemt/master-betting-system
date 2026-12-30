#!/usr/bin/env python3
"""DISC-015 input prep (lightweight, local control plane).

Builds compact read-only-derived panels under research/freebuff_runs/disc015_work/:
  agent37_in/panel_proxy.parquet  - multi-season proxy legs (fs_parlay_legs.parquet)
  agent37_in/panel_real.parquet   - Nov-Dec 2026 real Kalshi asks (fs_parlay_forward_legs.parquet)
  agent37_in/panel_f3.parquet     - Dec-2026 F3 quote_time_log audit (fbq793 f3_audit.parquet)
  agent37_in/parlay_calib_v1.json - production calibration map (copied, read-only)
  coverage.json                   - compact coverage summary

Event grouping id = 64-bit hash of (gid, market, side).
No SQLite. No writes outside research/freebuff_runs/disc015_work/.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import duckdb

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "disc015_work"
IN = WORK / "agent37_in"
IN.mkdir(parents=True, exist_ok=True)

HIST = ROOT / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet"
FWD = ROOT / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_forward_legs.parquet"
F3 = FR / "fbq793_work/inputs/f3_audit.parquet"
CALIB = ROOT / "data/parlay_calib_v1.json"
BAD_DATES = ("2026-11-28", "2026-11-29")


def main():
    con = duckdb.connect()
    con.execute("SET threads=1; SET memory_limit='350MB';")

    # ---------------- proxy multi-season panel ----------------
    con.execute(f"""
    CREATE OR REPLACE TABLE proxy AS
    SELECT sport, season, CAST(date AS VARCHAR) AS date,
           price_source AS source, market, side,
           CAST(ask AS DOUBLE) AS ask, CAST(fair AS DOUBLE) AS fair,
           CAST(hit AS TINYINT) AS hit,
           hash(CAST(gid AS VARCHAR) || '|' || CAST(market AS VARCHAR) || '|' || CAST(side AS VARCHAR)) AS event_id,
           CAST(FLOOR(CAST(ask AS DOUBLE) / 0.05) AS SMALLINT) AS band
    FROM read_parquet('{HIST}')
    WHERE ask IS NOT NULL AND ask > 0 AND ask < 1
      AND hit IN (0, 1)
      AND CAST(date AS VARCHAR) NOT IN ('{BAD_DATES[0]}', '{BAD_DATES[1]}')
    """)
    con.execute(f"COPY proxy TO '{IN / 'panel_proxy.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)")

    # ---------------- Nov-Dec 2026 real Kalshi asks ----------------
    con.execute(f"""
    CREATE OR REPLACE TABLE realp AS
    SELECT sport, season, CAST(date AS VARCHAR) AS date,
           price_source AS source, market, side,
           CAST(ask AS DOUBLE) AS ask, CAST(fair AS DOUBLE) AS fair,
           CAST(hit AS TINYINT) AS hit,
           hash(CAST(gid AS VARCHAR) || '|' || CAST(market AS VARCHAR) || '|' || CAST(side AS VARCHAR)) AS event_id,
           CAST(FLOOR(CAST(ask AS DOUBLE) / 0.05) AS SMALLINT) AS band
    FROM read_parquet('{FWD}')
    WHERE price_source = 'kalshi_ask'
      AND ask IS NOT NULL AND ask > 0 AND ask < 1
      AND hit IN (0, 1)
      AND CAST(date AS VARCHAR) NOT IN ('{BAD_DATES[0]}', '{BAD_DATES[1]}')
      AND CAST(date AS VARCHAR) >= '2026-11-01'
      AND CAST(date AS VARCHAR) <= '2026-12-31'
    """)
    con.execute(f"COPY realp TO '{IN / 'panel_real.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)")

    # ---------------- F3 quote_time_log Dec-2026 audit ----------------
    con.execute(f"""
    CREATE OR REPLACE TABLE f3 AS
    SELECT sport, '2026-27-Dec' AS season, CAST(slate_date AS VARCHAR) AS date,
           'kalshi_ask' AS source, series AS market, side,
           CAST(ask AS DOUBLE) AS ask, CAST(ask AS DOUBLE) AS fair,
           CAST(hit AS TINYINT) AS hit,
           hash(CAST(gid AS VARCHAR) || '|' || CAST(series AS VARCHAR) || '|' || CAST(side AS VARCHAR)) AS event_id,
           CAST(FLOOR(CAST(ask AS DOUBLE) / 0.05) AS SMALLINT) AS band
    FROM read_parquet('{F3}')
    WHERE ask_valid AND ask IS NOT NULL AND ask > 0 AND ask < 1 AND hit IN (0, 1)
    """)
    con.execute(f"COPY f3 TO '{IN / 'panel_f3.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)")

    shutil.copyfile(CALIB, IN / "parlay_calib_v1.json")

    # ---------------- coverage ----------------
    def rows(q):
        return [dict(zip([c[0] for c in con.description], r)) for r in con.execute(q).fetchall()]

    cov = {"proxy_by_sport_season_source": rows("""
        SELECT sport, season, source, COUNT(*) n, COUNT(DISTINCT date) dates,
               COUNT(DISTINCT event_id) events, MIN(date) dmin, MAX(date) dmax,
               AVG(ask) mean_ask, AVG(hit) mean_hit,
               AVG(CASE WHEN ask = fair THEN 1.0 ELSE 0.0 END) frac_ask_eq_fair
        FROM proxy GROUP BY 1,2,3 ORDER BY 1,2,3
    """),
        "proxy_bands": rows("""
        SELECT sport, season, band, COUNT(*) n, COUNT(DISTINCT event_id) events
        FROM proxy GROUP BY 1,2,3 ORDER BY 1,2,3
    """),
        "real_by_sport_season": rows("""
        SELECT sport, season, COUNT(*) n, COUNT(DISTINCT date) dates,
               COUNT(DISTINCT event_id) events, MIN(date) dmin, MAX(date) dmax,
               AVG(ask) mean_ask, AVG(hit) mean_hit,
               AVG(CASE WHEN ask = fair THEN 1.0 ELSE 0.0 END) frac_ask_eq_fair
        FROM realp GROUP BY 1,2 ORDER BY 1,2
    """),
        "real_bands": rows("""
        SELECT sport, season, band, COUNT(*) n, COUNT(DISTINCT event_id) events
        FROM realp GROUP BY 1,2,3 ORDER BY 1,2,3
    """),
        "f3_by_sport": rows("""
        SELECT sport, COUNT(*) n, COUNT(DISTINCT date) dates,
               COUNT(DISTINCT event_id) events, MIN(date) dmin, MAX(date) dmax,
               AVG(ask) mean_ask, AVG(hit) mean_hit
        FROM f3 GROUP BY 1 ORDER BY 1
    """),
        "f3_dates": rows("SELECT COUNT(DISTINCT date) n_dates, MIN(date) dmin, MAX(date) dmax FROM f3"),
        "bad_dates_present": {
            "proxy": rows("SELECT DISTINCT date FROM proxy WHERE date IN ('2026-11-28','2026-11-29')"),
            "real": rows("SELECT DISTINCT date FROM realp WHERE date IN ('2026-11-28','2026-11-29')"),
        },
        "file_sizes_bytes": {
            p.name: p.stat().st_size for p in IN.iterdir() if p.is_file()
        },
    }
    with open(WORK / "coverage.json", "w") as fh:
        json.dump(cov, fh, indent=2)
    print("proxy rows", con.execute("SELECT COUNT(*) FROM proxy").fetchone()[0])
    print("real rows", con.execute("SELECT COUNT(*) FROM realp").fetchone()[0])
    print("f3 rows", con.execute("SELECT COUNT(*) FROM f3").fetchone()[0])
    print("files", cov["file_sizes_bytes"])


if __name__ == "__main__":
    main()
