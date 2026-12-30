#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0150 prep -- build small derived inputs for Agent37.

Reads existing derived pkl files from the 0809-0006 study work directory
(read-only) and the shared team_games/consensus parquets, and writes two
compact input parquets into ./inputs:
  - hist_team_1h.parquet     : pre-2026 (seasons <= 2025-26) team averages of
                               1H points/share and Q1 points/share.
  - rolling_2026_panel.parquet: 2026-27 ET-dated game panel (ET date from
                               date_utc UTC -> America/New_York verified) with
                               actual Q1/1H/final team scores. Rolling stats
                               are computed inside the study strictly from
                               rows with et_date < slate date.

No protected DB is opened. No live models touched. Research only.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_fs_20261229_1856_0150_work"
INP = WORK / "inputs"
SRC = ROOT / "research/freebuff_runs/fbq_fs_20261228_0809_0006_work"
MAX_DATE = "2026-12-26"

# pkl uses short codes; period panel uses ticker codes.
CODE_MAP = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS",
            "UTAH": "UTA", "WSH": "WAS"}
NBA_CODES = {
    "ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DAL", "DEN", "DET",
    "GSW", "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN",
    "NOP", "NYK", "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SAS",
    "TOR", "UTA", "WAS",
}


def map_code(x):
    s = str(x)
    return CODE_MAP.get(s, s)


def main():
    INP.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------
    # Historical pre-2026 team 1H and Q1 scoring averages
    # ---------------------------------------------------------------
    h = pd.read_pickle(SRC / "_hist_panel.pkl")
    h25 = h[h["season"] == "2025-26"].copy()
    rows = []
    for r in h25.itertuples(index=False):
        for tm, opp, h1, fg in [
            (r.home_team, r.away_team, r.h1_home, r.home_score),
            (r.away_team, r.home_team, r.h1_away, r.away_score),
        ]:
            rows.append(dict(team=map_code(tm), opp=map_code(opp),
                             h1=float(h1), fg=float(fg)))
    h1df = pd.DataFrame(rows)
    h1df = h1df[h1df["team"].isin(NBA_CODES) & np.isfinite(h1df["h1"])
                & (h1df["fg"] > 0)].copy()
    h1df["h1_share"] = h1df["h1"] / h1df["fg"]
    hist1 = h1df.groupby("team").agg(
        hist_1h_off=("h1", "mean"),
        hist_1h_share=("h1_share", "mean"),
        n_h1_games=("h1", "size"),
    ).reset_index()
    sum1 = (h1df.groupby("team").agg(sh=("h1", "sum"), fg=("fg", "sum"))
            .reset_index())
    sum1["hist_1h_share_sum"] = sum1["sh"] / sum1["fg"]
    hist1 = hist1.merge(sum1[["team", "hist_1h_share_sum"]], on="team", how="left")

    q = pd.read_pickle(SRC / "_pq_team_q1.pkl")
    q = q[q["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    q["team"] = q["team"].map(map_code)
    q = q[q["team"].isin(NBA_CODES) & np.isfinite(pd.to_numeric(q["q1_pts"], errors="coerce"))
          & (pd.to_numeric(q["full_derived"], errors="coerce") > 0)].copy()
    q["q1_pts"] = pd.to_numeric(q["q1_pts"], errors="coerce")
    q["full_derived"] = pd.to_numeric(q["full_derived"], errors="coerce")
    q["q1_share"] = q["q1_pts"] / q["full_derived"]
    histq = q.groupby("team").agg(
        hist_q1_off=("q1_pts", "mean"),
        hist_q1_share=("q1_share", "mean"),
        hist_fg_off=("full_derived", "mean"),
        n_q1_games=("q1_pts", "size"),
    ).reset_index()

    hist = hist1.merge(histq, on="team", how="outer")
    hist.to_parquet(INP / "hist_team_1h.parquet", index=False)
    print(f"hist_team_1h rows={len(hist)} cols={hist.columns.tolist()}")
    print(hist.head(3).to_string())

    # ---------------------------------------------------------------
    # 2026-27 game panel with verified ET dates
    # ---------------------------------------------------------------
    p = pd.read_pickle(SRC / "_panel_2026.pkl").copy()
    p["et_date_from_utc"] = (pd.to_datetime(p["date_utc"], utc=True)
                             .dt.tz_convert("America/New_York")
                             .dt.strftime("%Y-%m-%d"))
    assert (p["et_date_from_utc"] == p["et_date"].astype(str)).all(), \
        "ET date mismatch between stored and converted et_date"
    out = pd.DataFrame({
        "et_date": p["et_date_from_utc"],
        "game_id": p["gid"].astype(str),
        "home": p["home"].map(map_code),
        "away": p["away"].map(map_code),
        "h1_home": pd.to_numeric(p["h1_home"], errors="coerce"),
        "h1_away": pd.to_numeric(p["h1_away"], errors="coerce"),
        "q1_home": pd.to_numeric(p["q1_home"], errors="coerce"),
        "q1_away": pd.to_numeric(p["q1_away"], errors="coerce"),
        "home_score": pd.to_numeric(p["home_score"], errors="coerce"),
        "away_score": pd.to_numeric(p["away_score"], errors="coerce"),
    })
    out = out[out["et_date"] <= MAX_DATE].copy()
    out = out.dropna(subset=["h1_home", "h1_away", "q1_home", "q1_away",
                             "home_score", "away_score"]).copy()
    out = out[out["home"].isin(NBA_CODES) & out["away"].isin(NBA_CODES)]
    out.to_parquet(INP / "rolling_2026_panel.parquet", index=False)
    print(f"rolling_2026_panel rows={len(out)} dates={out['et_date'].nunique()} "
          f"range={out['et_date'].min()}..{out['et_date'].max()}")

    # ---------------------------------------------------------------
    # Copy small shared inputs + loader into ./inputs (single files)
    # ---------------------------------------------------------------
    shutil.copy2(ROOT / "research/freebuff_runs/master_audit_work/period_loader.py",
                 INP / "period_loader.py")
    shutil.copy2(ROOT / "research/freebuff_runs/matchup_rating_work/consensus_games.parquet",
                 INP / "consensus_games.parquet")
    shutil.copy2(ROOT / "research/freebuff_runs/matchup_rating_work/team_games.parquet",
                 INP / "team_games.parquet")
    print("copied loader + consensus_games + team_games to", INP)


if __name__ == "__main__":
    main()
