#!/usr/bin/env python3
"""DISC-012: build compact input panel + coverage audit for base-rate prior shift.

Local step is strictly lightweight (column extraction / filtering / small summaries).
Heavy modeling and bootstrap run on Agent37 (see disc012_analysis.py).
Read-only derived parquet inputs only; no SQLite opened, no live files touched.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "disc012_work"
IN = WORK / "agent37_in"
IN.mkdir(parents=True, exist_ok=True)

HIST = ROOT / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet"
FWD = ROOT / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_forward_legs.parquet"
F3 = FR / "fbq793_work/inputs/f3_audit.parquet"

BAD_DATES = {"2026-11-28", "2026-11-29"}
ASK_MIN = 0.90


def main():
    # ---------------- historical panel ----------------
    cols = ["sport", "season", "date", "gid", "market", "side",
            "ask", "fair", "hit", "price_source", "f_p_model", "alt_dist"]
    h = pd.read_parquet(HIST, columns=cols)
    h["date"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["ask", "fair", "hit", "f_p_model", "alt_dist"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")

    nba = h[(h["sport"] == "NBA") & (h["season"].isin(["2023-24", "2024-25", "2025-26"]))].copy()
    nba_proxy = nba[(nba["price_source"] == "translated_main_fair") &
                    (nba["ask"] >= ASK_MIN) & (nba["ask"] < 1.0) &
                    (nba["hit"].isin([0, 1]))].copy()
    nba_proxy["panel"] = "nba_translated_proxy"
    nba_proxy["p_model"] = np.nan
    nba_realvig = nba[(nba["price_source"] == "consensus_main") &
                      (nba["ask"] >= ASK_MIN) & (nba["ask"] < 1.0) &
                      (nba["hit"].isin([0, 1]))].copy()
    nba_realvig["panel"] = "nba_consensus_realvig"
    nba_realvig["p_model"] = np.nan

    nca = h[(h["sport"] == "NCAAB") & (h["price_source"] == "book_game_contract") &
            (h["season"].isin(["2024-25", "2025-26"]))].copy()
    # keep all NCAAB rows for both ask>=0.90 primary and f_p_model>=0.90 sensitivity
    nca = nca[nca["hit"].isin([0, 1]) & (nca["ask"] > 0) & (nca["ask"] < 1)].copy()
    nca["panel"] = "ncaab_hist"
    nca["p_model"] = pd.to_numeric(nca["f_p_model"], errors="coerce")
    nca = nca[((nca["ask"] >= ASK_MIN) | (nca["p_model"] >= ASK_MIN))].copy()

    # ---------------- forward panel ----------------
    cols_f = ["sport", "season", "date", "gid", "market", "side",
              "ask", "fair", "hit", "price_source", "f_p_model"]
    f = pd.read_parquet(FWD, columns=cols_f)
    f["date"] = pd.to_datetime(f["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["ask", "fair", "hit", "f_p_model"]:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f[(f["price_source"] == "kalshi_ask") & (~f["date"].isin(BAD_DATES)) &
          (f["ask"] > 0) & (f["ask"] < 1) & (f["hit"].isin([0, 1]))].copy()

    nca_fwd = f[(f["sport"] == "NCAAB") &
                (f["season"].isin(["2026-27-Nov", "2026-27-Dec"]))].copy()
    nca_fwd["season"] = "2026-27"
    nca_fwd["panel"] = "ncaab_fwd"
    nca_fwd["p_model"] = pd.to_numeric(nca_fwd["f_p_model"], errors="coerce")
    nca_fwd = nca_fwd[((nca_fwd["ask"] >= ASK_MIN) | (nca_fwd["p_model"] >= ASK_MIN))].copy()

    nba_fwd = f[(f["sport"] == "NBA") & (f["season"] == "2026-27-Dec") &
                (f["ask"] >= ASK_MIN)].copy()
    nba_fwd["season"] = "2026-27"
    nba_fwd["panel"] = "nba_fwd_dec"
    nba_fwd["p_model"] = np.nan

    keep = ["panel", "sport", "season", "date", "gid", "market", "side",
            "ask", "fair", "hit", "price_source", "p_model"]
    panel = pd.concat([nba_proxy[keep], nba_realvig[keep], nca[keep],
                       nca_fwd[keep], nba_fwd[keep]], ignore_index=True)
    panel["gid"] = panel["gid"].astype(str)
    panel["date"] = panel["date"].astype(str)
    panel.to_parquet(IN / "panel.parquet", index=False)
    print("panel rows", len(panel), "bytes", (IN / "panel.parquet").stat().st_size)

    # ---------------- coverage audit ----------------
    cov = {}
    cov["panel_rows"] = int(len(panel))
    cov["by_panel_season"] = (
        panel.groupby(["panel", "sport", "season"])
        .agg(n=("hit", "size"), dates=("date", "nunique"), games=("gid", "nunique"),
             dmin=("date", "min"), dmax=("date", "max"),
             mean_ask=("ask", "mean"), mean_hit=("hit", "mean"),
             n_ask90=("ask", lambda s: int((s >= ASK_MIN).sum())))
        .reset_index()
        .to_dict("records")
    )
    # 90%+ ask subsets by panel/season/market/side for the four blocks
    a90 = panel[(panel["ask"] >= ASK_MIN) & (panel["ask"] < 1.0)].copy()
    cov["ask90_by_panel_season"] = (
        a90.groupby(["panel", "sport", "season"])
        .agg(n=("hit", "size"), dates=("date", "nunique"), games=("gid", "nunique"),
             dmin=("date", "min"), dmax=("date", "max"),
             mean_ask=("ask", "mean"), mean_hit=("hit", "mean"),
             ask_minus_hit_pp=("ask", lambda s: np.nan))
        .drop(columns=["ask_minus_hit_pp"])
        .reset_index()
        .assign(ask_minus_hit_pp=lambda d: 100 * (d["mean_ask"] - d["mean_hit"]))
        .to_dict("records")
    )
    cov["ask90_hist_cells"] = (
        a90[a90["panel"].isin(["nba_translated_proxy", "ncaab_hist"])]
        .groupby(["panel", "sport", "season", "market", "side"])
        .agg(n=("hit", "size"), mean_ask=("ask", "mean"), hit_rate=("hit", "mean"))
        .reset_index().to_dict("records")
    )
    cov["ncaab_fwd_90_by_market_side"] = (
        a90[a90["panel"] == "ncaab_fwd"]
        .groupby(["season", "market", "side"])
        .agg(n=("hit", "size"), dates=("date", "nunique"), games=("gid", "nunique"),
             mean_ask=("ask", "mean"), hit_rate=("hit", "mean"))
        .reset_index().to_dict("records")
    )
    cov["ncaab_fwd_dates"] = {
        "min": str(a90[a90["panel"] == "ncaab_fwd"]["date"].min()),
        "max": str(a90[a90["panel"] == "ncaab_fwd"]["date"].max()),
        "n_dates_all": int(panel[panel["panel"] == "ncaab_fwd"]["date"].nunique()),
        "n_dates_ask90": int(a90[a90["panel"] == "ncaab_fwd"]["date"].nunique()),
        "bad_dates_present": sorted(set(panel["date"]) & BAD_DATES),
        "nov_dates": int(panel[(panel["panel"] == "ncaab_fwd") &
                               (panel["season"] == "2026-27") &
                               (panel["date"] < "2026-12-01")]["date"].nunique()),
        "dec_dates": int(panel[(panel["panel"] == "ncaab_fwd") &
                               (panel["date"] >= "2026-12-01")]["date"].nunique()),
    }
    cov["ncaab_fwd_season_split"] = (
        panel[panel["panel"] == "ncaab_fwd"].assign(
            part=lambda d: np.where(d["date"] < "2026-12-01", "Nov", "Dec"))
        .groupby("part").agg(n=("hit", "size"), dates=("date", "nunique"),
                             games=("gid", "nunique")).to_dict("index")
    )
    # f_p_model 90%+ sensitivity coverage
    cov["ncaab_modelp90"] = (
        panel[panel["panel"].isin(["ncaab_hist", "ncaab_fwd"]) &
              (panel["p_model"] >= ASK_MIN)]
        .groupby(["panel", "season"])
        .agg(n=("hit", "size"), dates=("date", "nunique"), games=("gid", "nunique"),
             mean_p=("p_model", "mean"), mean_ask=("ask", "mean"),
             mean_hit=("hit", "mean"))
        .reset_index().to_dict("records")
    )
    # real-vig consensus_main NBA coverage
    rv = panel[panel["panel"] == "nba_consensus_realvig"]
    cov["nba_realvig_consensus_ask90"] = {
        "rows": int(len(rv)),
        "dates": int(rv["date"].nunique()),
        "games": int(rv["gid"].nunique()),
        "mean_ask": float(rv["ask"].mean()) if len(rv) else None,
        "mean_hit": float(rv["hit"].mean()) if len(rv) else None,
        "by_season": rv.groupby("season").size().to_dict() if len(rv) else {},
    }

    # full F3 coverage audit (derived multi-date quote_time_log + results panel)
    try:
        f3 = pd.read_parquet(F3, columns=["slate_date", "sport", "hit", "ask_valid"])
        f3 = f3[f3["ask_valid"] == True]
        cov["f3_audit"] = {
            "source": "research/freebuff_runs/fbq793_work/inputs/f3_audit.parquet",
            "rows": int(len(f3)),
            "et_dates": int(f3["slate_date"].nunique()),
            "dmin": str(f3["slate_date"].min()),
            "dmax": str(f3["slate_date"].max()),
            "by_sport": f3.groupby("sport").size().to_dict(),
            "gate_15_dates_23k_legs": bool(f3["slate_date"].nunique() >= 15 and len(f3) >= 23000),
        }
    except Exception as e:
        cov["f3_audit"] = {"error": str(e)}

    (IN / "coverage.json").write_text(json.dumps(cov, indent=1, default=str))
    print(json.dumps(cov["ask90_by_panel_season"], indent=1))
    print("f3", cov.get("f3_audit"))


if __name__ == "__main__":
    main()
