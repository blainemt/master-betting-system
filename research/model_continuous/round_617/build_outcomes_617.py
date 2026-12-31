#!/usr/bin/env python3
"""Round 617 outcome tables for NBA and NHL (local tiny read-only build).

Builds:
  outcomes_identity_617.parquet  (sport, gid, date, home, away) -- no scores,
      used for the outcome-free preflight match coverage.
  outcomes_full_617.parquet      (sport, gid, date, home, away, hs, as_)
  outcomes_617_meta.json         -- counts, duplicates, conflicts, validation.

Sources (read-only):
  NBA: research/model_continuous/round_599/nba_outcomes_599.parquet
       validated against research/runpod_gpu/batch19_build/data/nba_games.parquet
  NHL: research/runpod_gpu/batch19_build/data/nhl_games.parquet
       validated against research/model_continuous/round_598/panel_598.csv.gz
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
WIN_START, WIN_END = "2024-09-01", "2026-09-01"
NBA_OUT = ROOT / "research/model_continuous/round_599/nba_outcomes_599.parquet"
NBA_VAL = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
NHL_OUT = ROOT / "research/runpod_gpu/batch19_build/data/nhl_games.parquet"
NHL_VAL = ROOT / "research/model_continuous/round_598/panel_598.csv.gz"


def clean(df, sport):
    df = df.copy()
    df["sport"] = sport
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str).str[:10]
    df["home"] = df["home"].astype(str)
    df["away"] = df["away"].astype(str)
    df["hs"] = pd.to_numeric(df["hs"], errors="coerce")
    df["as_"] = pd.to_numeric(df["as_"], errors="coerce")
    n_in = len(df)
    df = df[df["date"].notna()]
    df = df[(df["date"] >= WIN_START) & (df["date"] < WIN_END)]
    n_window = len(df)
    n_missing_scores = int(df[["hs", "as_"]].isna().any(axis=1).sum())
    df = df[df["hs"].notna() & df["as_"].notna()].copy()
    # dedupe by gid; drop conflicting score/date/home/away gids
    pairs = df.groupby("gid").agg(
        n=("hs", "size"),
        n_scores=("hs", lambda s: len(set(zip(s, df.loc[s.index, "as_"])))),
        date=("date", "first"), home=("home", "first"), away=("away", "first"),
        hs=("hs", "first"), as_=("as_", "first")).reset_index()
    conflicts = pairs[pairs["n_scores"] > 1]["gid"].tolist()
    dups = int((pairs["n"] > 1).sum())
    out = pairs[pairs["n_scores"] == 1][["gid", "date", "home", "away", "hs", "as_"]].copy()
    out.insert(0, "sport", sport)
    out["hs"] = out["hs"].astype(float)
    out["as_"] = out["as_"].astype(float)
    meta = {
        "rows_in_source": int(n_in), "rows_in_window": int(n_window),
        "missing_scores_dropped": n_missing_scores,
        "duplicate_gid_rows": dups, "conflict_gids_dropped": len(conflicts),
        "conflict_gid_sample": conflicts[:10],
        "games": int(len(out)),
        "date_range": [str(out["date"].min()), str(out["date"].max())],
    }
    return out, meta


def main():
    nb = pd.read_parquet(NBA_OUT)
    nba, nba_meta = clean(nb, "nba")
    nh = pd.read_parquet(NHL_OUT).rename(columns={"home_score": "hs", "away_score": "as_"})
    nhl, nhl_meta = clean(nh, "nhl")

    # score-table validation 1: NBA nba_outcomes_599 vs batch19 nba_games.parquet
    nv = pd.read_parquet(NBA_VAL).rename(columns={"home_score": "hs_v", "away_score": "as_v"})
    nv["gid"] = nv["gid"].astype(str)
    m = nba.merge(nv[["gid", "hs_v", "as_v"]], on="gid", how="inner")
    nba_val = {
        "compared": int(len(m)),
        "agree": int(((m["hs"] == m["hs_v"]) & (m["as_"] == m["as_v"])).sum()),
        "mismatches": int(((m["hs"] != m["hs_v"]) | (m["as_"] != m["as_v"])).sum()),
    }
    # score-table validation 2: NHL batch19 nhl_games vs round-598 settled panel
    hv = pd.read_csv(NHL_VAL, usecols=["gid", "hs", "as_"])
    hv["gid"] = hv["gid"].astype(str)
    hv = hv.drop_duplicates("gid")
    m2 = nhl.merge(hv.rename(columns={"hs": "hs_v", "as_": "as_v"}), on="gid", how="inner")
    nhl_val = {
        "compared": int(len(m2)),
        "agree": int(((m2["hs"] == m2["hs_v"]) & (m2["as_"] == m2["as_v"])).sum()),
        "mismatches": int(((m2["hs"] != m2["hs_v"]) | (m2["as_"] != m2["as_v"])).sum()),
    }

    ident = pd.concat([nba[["sport", "gid", "date", "home", "away"]],
                       nhl[["sport", "gid", "date", "home", "away"]]], ignore_index=True)
    full = pd.concat([nba, nhl], ignore_index=True)
    ident.to_parquet(ROUND / "outcomes_identity_617.parquet", index=False)
    full.to_parquet(ROUND / "outcomes_full_617.parquet", index=False)
    meta = {
        "window_pt": [WIN_START, WIN_END],
        "nba": nba_meta, "nhl": nhl_meta,
        "nba_score_validation_vs_batch19": nba_val,
        "nhl_score_validation_vs_round598_panel": nhl_val,
        "identity_rows": int(len(ident)), "full_rows": int(len(full)),
    }
    (ROUND / "outcomes_617_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2), flush=True)
    if nba_val["mismatches"] != 0 or nhl_val["mismatches"] != 0:
        raise SystemExit("OUTCOME SCORE VALIDATION FAILED")


if __name__ == "__main__":
    main()
