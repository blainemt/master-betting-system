#!/usr/bin/env python3
"""Round 599 post-PREREG light local outcome parse.

Builds the compact enriched NBA outcome table `nba_outcomes_599.parquet`
(columns: gid, date, home, away, hs, as_, srcs) from four read-only local
sources, with the pre-registered cross-source conflict rule:
  group by gid; if >1 distinct (home, hs, away, as_) -> drop gid (score_conflict);
  else keep one row, srcs = sorted set of source tags.
NO fitting, NO outcome-vs-factor scoring, NO joins to the odds panel (scoring
runs off-box on Agent37).
Writes outcomes_599_meta.json too.
"""
from __future__ import annotations

import glob
import json
import os
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
REPO = Path("/workspace/master-betting")
OUT = ROOT / "nba_outcomes_599.parquet"

NBA_ABBRS = {
    "ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS",
    "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NO", "NY",
    "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SA", "TOR", "UTAH", "WSH",
}


def to_int_score(v):
    try:
        f = float(v)
        if f != f:  # NaN
            return None
        return int(round(f))
    except Exception:
        return None


def add(rows, gid, dt, home, away, hs, as_, src):
    if gid is None or hs is None or as_ is None:
        return
    gid = str(gid).strip()
    home = str(home).strip() if home is not None else ""
    away = str(away).strip() if away is not None else ""
    if not gid or not home or not away or home == away:
        return
    if home not in NBA_ABBRS or away not in NBA_ABBRS:
        return
    if not dt:
        return
    rows.append({"gid": gid, "date": str(dt)[:10], "home": home, "away": away,
                 "hs": int(hs), "as_": int(as_), "src": src})


def parse_espn_events(path, src, rows):
    try:
        d = json.load(open(path))
    except Exception:
        return
    if not isinstance(d, dict):
        return
    for e in d.get("events", []):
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
                home[0]["team"]["abbreviation"], away[0]["team"]["abbreviation"],
                to_int_score(home[0].get("score")), to_int_score(away[0].get("score")), src)
        except Exception:
            continue


def main():
    rows = []
    # (a) nba_games.parquet
    g = pd.read_parquet(REPO / "research/runpod_gpu/batch14_build/data/nba_games.parquet")
    for r in g.itertuples(index=False):
        add(rows, r.gid, str(r.date)[:10], r.home, r.away,
            to_int_score(r.home_score), to_int_score(r.away_score), "nba_games")
    n_nba_games = len(rows)
    # (b) grading files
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
                home[0]["team"]["abbreviation"], away[0]["team"]["abbreviation"],
                to_int_score(home[0].get("score")), to_int_score(away[0].get("score")), "grading")
        except Exception:
            continue
    n_after_grading = len(rows)
    # (c)(d)(e) scoreboard_updates, updates, scoreboard
    before = len(rows)
    for src, pat in [("scoreboard_updates", str(REPO / "data/raw/nba_v2/scoreboard_updates/*.json")),
                     ("updates", str(REPO / "data/raw/nba_v2/updates/*/*.json")),
                     ("scoreboard", str(REPO / "data/raw/nba_v2/scoreboard/*.json"))]:
        for f in sorted(glob.glob(pat)):
            parse_espn_events(f, src, rows)
    n_after_aux = len(rows)

    df = pd.DataFrame(rows)
    src_row_counts = df["src"].value_counts().to_dict() if len(df) else {}
    # conflict rule per gid
    conflicts = []
    kept = []
    srcs_by_gid = defaultdict(set)
    for r in df.itertuples(index=False):
        srcs_by_gid[str(r.gid)].add(str(r.src))
    for gid, grp in df.groupby("gid", sort=True):
        tuples = set(zip(grp["home"].astype(str), grp["hs"].astype(int),
                         grp["away"].astype(str), grp["as_"].astype(int)))
        if len(tuples) > 1:
            conflicts.append({"gid": str(gid), "variants": sorted(
                [{"home": h, "hs": hs, "away": a, "as": as_} for h, hs, a, as_ in tuples],
                key=lambda x: (x["home"], x["hs"], x["away"], x["as"]))})
            continue
        h, hs, a, as_ = next(iter(tuples))
        dates = sorted(set(grp["date"].astype(str)))
        kept.append({"gid": str(gid), "date": dates[0], "home": h, "away": a,
                     "hs": int(hs), "as_": int(as_),
                     "srcs": "|".join(sorted(srcs_by_gid[str(gid)]))})
    out = pd.DataFrame(kept).sort_values("gid").reset_index(drop=True)
    out["date"] = out["date"].astype(str).str[:10]
    out.to_parquet(OUT, index=False)

    meta = {
        "source_rows_parsed": {
            "nba_games": int(n_nba_games),
            "grading_added_rows": int(n_after_grading - n_nba_games),
            "scoreboard_sources_added_rows": int(n_after_aux - n_after_grading),
            "total_rows": int(len(df)),
            "by_src": {str(k): int(v) for k, v in src_row_counts.items()},
        },
        "unique_gids_raw": int(df["gid"].nunique()),
        "score_conflict_gids": len(conflicts),
        "score_conflict_examples": conflicts[:20],
        "kept_gids": int(len(out)),
        "kept_by_srcs": {str(k): int(v) for k, v in out["srcs"].value_counts().items()},
        "kept_by_month": {str(k): int(v) for k, v in out["date"].str[:7].value_counts().sort_index().items()},
    }
    (ROOT / "outcomes_599_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: v for k, v in meta.items() if k != "score_conflict_examples"}, indent=2), flush=True)
    if conflicts:
        print("conflict examples:", json.dumps(conflicts[:5])[:1500], flush=True)


if __name__ == "__main__":
    main()
