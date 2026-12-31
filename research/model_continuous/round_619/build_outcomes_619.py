#!/usr/bin/env python3
"""Round 619 outcome tables for NCAAB (local tiny read-only build from
data/cbb/games.parquet seasons 2025, 2026, 2027: state=post, final=True,
non-missing scores).

Builds:
  outcomes_identity_619.parquet  (sport, gid, date, utc_date, home, away,
      home_display, away_display, season) -- no scores; used for outcome-free
      preflight match coverage.
  outcomes_full_619.parquet      (same + hs, as_, start_utc)
  outcomes_619_meta.json

Also copies the four prior settled NCAAB leg CSVs (for settlement-mapper
validation in the off-box worker) into this round folder.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "data/cbb/games.parquet"
PRIOR = [
    ("legs_dec28_qtl_ncaab_residual.csv",
     ROOT / "research/model_continuous/round_589/legs_dec28_qtl_ncaab_residual.csv"),
    ("legs_dec28_qtl_ncaab_tracker.csv",
     ROOT / "research/model_continuous/round_591/legs_dec28_qtl_ncaab_tracker.csv"),
    ("legs_dec28_ncaab_residual_nonchalk_yes.csv",
     ROOT / "research/model_continuous/round_596/legs_dec28_ncaab_residual_nonchalk_yes.csv"),
    ("legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv",
     ROOT / "research/model_continuous/round_555/legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv"),
]


def main():
    g = pd.read_parquet(SRC)
    n_in = int(len(g))
    d = g[g["season"].isin([2025, 2026, 2027])].copy()
    n_season = int(len(d))
    d = d[(d["state"] == "post") & (d["final"] == True)].copy()
    n_post = int(len(d))
    d["hs"] = pd.to_numeric(d["home_score"], errors="coerce")
    d["as_"] = pd.to_numeric(d["away_score"], errors="coerce")
    n_noscore = int((d["hs"].isna() | d["as_"].isna()).sum())
    d = d[d["hs"].notna() & d["as_"].notna()].copy()
    d["gid"] = d["game_id"].astype(str)
    d["start_utc"] = pd.to_datetime(d["start_utc"], utc=True, errors="coerce")
    d["date"] = d["start_utc"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    d["utc_date"] = d["start_utc"].dt.strftime("%Y-%m-%d")
    d = d[d["date"].notna() & d["utc_date"].notna()].copy()
    agg = d.groupby("gid").agg(hs_n=("hs", "nunique"), as_n=("as_", "nunique"))
    conflict = sorted(agg[(agg.hs_n > 1) | (agg.as_n > 1)].index.astype(str).tolist())
    d = d[~d["gid"].isin(set(conflict))].copy()
    dup_rows = int(d.duplicated("gid").sum())
    d = d.sort_values(["gid", "date"]).drop_duplicates("gid", keep="first").copy()
    d["sport"] = "ncaab"
    d["home"] = d["home_name"].astype(str)
    d["away"] = d["away_name"].astype(str)
    d["home_display"] = d["home_display"].astype(str)
    d["away_display"] = d["away_display"].astype(str)
    cols = ["sport", "gid", "date", "utc_date", "home", "away",
            "home_display", "away_display", "season"]
    full = d[cols + ["hs", "as_", "start_utc"]].copy()
    ident = full[cols].copy()
    ident.to_parquet(ROUND / "outcomes_identity_619.parquet", index=False)
    full.to_parquet(ROUND / "outcomes_full_619.parquet", index=False)
    copied = []
    for name, src in PRIOR:
        if src.exists():
            shutil.copy2(src, ROUND / name)
            copied.append(name)
    meta = {
        "source": str(SRC.relative_to(ROOT)),
        "rows_in_source": n_in,
        "rows_seasons_2025_2026_2027": n_season,
        "rows_post_final": n_post,
        "missing_score_cells": n_noscore,
        "conflict_gids_dropped": len(conflict),
        "duplicate_gid_rows": dup_rows,
        "full_rows": int(len(full)),
        "identity_rows": int(len(ident)),
        "date_range": [str(full["date"].min()), str(full["date"].max())],
        "by_season": {str(int(k)): int(v) for k, v in full["season"].value_counts().sort_index().items()},
        "seasons_selected": [2025, 2026, 2027],
        "prior_leg_csvs_copied": copied,
    }
    (ROUND / "outcomes_619_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
