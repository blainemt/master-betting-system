#!/usr/bin/env python3
"""Round 618 outcome tables for NCAAF (local tiny read-only build from the
round 614 multi-season schedule table, which round 614 already validated
314/314 against data/raw/cfb/games.jsonl).

Builds:
  outcomes_identity_618.parquet  (sport, gid, date, utc_date, home, away) --
      no scores; holdout rows excluded; used for outcome-free preflight.
  outcomes_full_618.parquet      (sport, gid, date, utc_date, home, away, hs,
      as_, season, week, neutral_site, conference_game, fbs_game, is_holdout)
  outcomes_618_meta.json
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/model_continuous/round_614/ncaaf_schedule_outcomes.parquet"
VAL = ROOT / "research/model_continuous/round_614/cfb_games_validation.parquet"


def main():
    d = pd.read_parquet(SRC).copy()
    d["sport"] = "ncaaf"
    d["gid"] = d["game_id"].astype(str)
    d["date"] = d["pt_date"].astype(str)
    d["utc_date"] = d["utc_date"].astype(str)
    d["home"] = d["home_team"].astype(str)
    d["away"] = d["away_team"].astype(str)
    d["hs"] = pd.to_numeric(d["home_points"], errors="coerce")
    d["as_"] = pd.to_numeric(d["away_points"], errors="coerce")
    n_in = int(len(d))
    n_hold = int((d["is_holdout"].fillna(0).astype(int) == 1).sum())
    d = d[d["is_holdout"].fillna(0).astype(int) == 0].copy()
    n_noscore = int(d["hs"].isna().sum() + d["as_"].isna().sum())
    d = d[d["hs"].notna() & d["as_"].notna()].copy()
    # conflict / dedupe on gid
    agg = d.groupby("gid").agg(hs_n=("hs", "nunique"), as_n=("as_", "nunique"))
    conflict = sorted(agg[(agg.hs_n > 1) | (agg.as_n > 1)].index.astype(str).tolist())
    d = d[~d["gid"].isin(set(conflict))].copy()
    dup_rows = int(d.duplicated("gid").sum())
    d = d.sort_values(["gid", "date"]).drop_duplicates("gid", keep="first").copy()
    full = d[["sport", "gid", "date", "utc_date", "home", "away", "hs", "as_",
              "season", "week", "neutral_site", "conference_game", "fbs_game"]].copy()
    ident = full[["sport", "gid", "date", "utc_date", "home", "away"]].copy()
    ident.to_parquet(ROUND / "outcomes_identity_618.parquet", index=False)
    full.to_parquet(ROUND / "outcomes_full_618.parquet", index=False)
    vdst = ROUND / "cfb_games_validation.parquet"
    if VAL.exists() and not vdst.exists():
        shutil.copy2(VAL, vdst)
    meta = {
        "source": str(SRC.relative_to(ROOT)),
        "rows_in_source": n_in,
        "holdout_rows_excluded": n_hold,
        "missing_score_cells": n_noscore,
        "conflict_gids_dropped": len(conflict),
        "duplicate_gid_rows": dup_rows,
        "full_rows": int(len(full)),
        "identity_rows": int(len(ident)),
        "date_range": [str(full["date"].min()), str(full["date"].max())],
        "by_season": {str(int(k)): int(v) for k, v in full["season"].value_counts().sort_index().items()},
        "validation_source_copied": str(vdst.exists()),
    }
    (ROUND / "outcomes_618_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
