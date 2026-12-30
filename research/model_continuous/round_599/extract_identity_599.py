#!/usr/bin/env python3
"""Round 599 OUTCOME-FREE identity-only extract of the enriched NBA outcome set.

Reads ONLY completion status, team abbreviations and dates (NO scores, NO
wins/losses). Writes `nba_outcomes_identity_599.csv` with columns
gid,date,home,away,src for outcome-free match-coverage preflight.

Sources (all local, read-only):
  - research/runpod_gpu/batch14_build/data/nba_games.parquet (gid,date,home,away)
  - data/raw/grading/espn_nba_<gid>.json (header.competitions[0])
  - data/raw/nba_v2/scoreboard_updates/*.json
  - data/raw/nba_v2/updates/*/*.json
  - data/raw/nba_v2/scoreboard/*.json
"""
from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
REPO = Path("/workspace/master-betting")
OUT = ROOT / "nba_outcomes_identity_599.csv"


def add(rows, gid, dt, home, away, src):
    gid = str(gid)
    if gid not in rows:
        rows[gid] = {"gid": gid, "date": str(dt)[:10], "home": str(home),
                     "away": str(away), "src": src}


def parse_espn_file(path, src, rows):
    try:
        d = json.load(open(path))
    except Exception:
        return
    if not isinstance(d, dict):
        return
    evs = d.get("events", [])
    for e in evs:
        comps = e.get("competitions", [])
        if not comps:
            continue
        c = comps[0]
        st = c.get("status", {}).get("type", {})
        if not st.get("completed"):
            continue
        cs = c.get("competitors", [])
        home = [t for t in cs if t.get("homeAway") == "home"]
        away = [t for t in cs if t.get("homeAway") == "away"]
        if len(home) != 1 or len(away) != 1:
            continue
        try:
            add(rows, e.get("id") or c.get("id"), str(e.get("date") or c.get("date"))[:10],
                home[0]["team"]["abbreviation"], away[0]["team"]["abbreviation"], src)
        except Exception:
            continue


def main():
    rows = {}
    # 1. grading files: header structure
    for f in sorted(glob.glob(str(REPO / "data/raw/grading/espn_nba_*.json"))):
        gid = os.path.basename(f).replace("espn_nba_", "").replace(".json", "")
        try:
            d = json.load(open(f))
            comp = d.get("header", {}).get("competitions", [{}])[0]
            st = comp.get("status", {}).get("type", {})
            if not st.get("completed"):
                continue
            cs = comp.get("competitors", [])
            home = [t for t in cs if t.get("homeAway") == "home"]
            away = [t for t in cs if t.get("homeAway") == "away"]
            if len(home) != 1 or len(away) != 1:
                continue
            add(rows, gid, str(comp.get("date"))[:10],
                home[0]["team"]["abbreviation"], away[0]["team"]["abbreviation"], "grading")
        except Exception:
            continue
    # 2. scoreboard / updates files
    for src, pat in [("scoreboard_updates", str(REPO / "data/raw/nba_v2/scoreboard_updates/*.json")),
                     ("updates", str(REPO / "data/raw/nba_v2/updates/*/*.json")),
                     ("scoreboard", str(REPO / "data/raw/nba_v2/scoreboard/*.json"))]:
        for f in sorted(glob.glob(pat)):
            parse_espn_file(f, src, rows)
    # 3. nba_games.parquet identity columns only
    g = pd.read_parquet(Path("/workspace/master-betting/research/runpod_gpu/batch14_build/data/nba_games.parquet"),
                        columns=["gid", "date", "home", "away"])
    for r in g.itertuples(index=False):
        add(rows, r.gid, str(r.date)[:10], r.home, r.away, "nba_games")
    df = pd.DataFrame(list(rows.values())).sort_values("gid").reset_index(drop=True)
    df.to_csv(OUT, index=False)
    print("identity rows", len(df), "by src", df["src"].value_counts().to_dict(), flush=True)
    print("by month", df["date"].str[:7].value_counts().sort_index().to_dict(), flush=True)


if __name__ == "__main__":
    main()
