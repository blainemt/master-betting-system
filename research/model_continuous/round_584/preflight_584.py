#!/usr/bin/env python3
"""Round 584 metadata-only preflight: NFL main-line player props on the 2026-27
sharp bookmaker tape. Reads the tape only (no outcome join, no outcome-conditioned
statistic). Writes research/model_continuous/round_584/preflight_584.json."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"

MARKETS = ["player_pass_yds", "player_reception_yds", "player_receptions",
           "player_rush_yds", "player_pass_tds", "player_anytime_td"]


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def main():
    s = pq.read_table(TAPE, columns=[
        "sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team",
        "away_team", "bookmaker", "market", "outcome", "player", "point", "price"]).to_pandas()
    a = s[(s["sport"] == "nfl") & (s["market"].isin(MARKETS))].copy()
    meta = {}
    meta["rows_by_market_kind_raw"] = {f"{k[0]}|{k[1]}": int(v) for k, v in a.groupby(["market", "kind"]).size().items()}
    meta["kinds"] = sorted(a["kind"].dropna().unique().tolist())
    meta["outcomes"] = sorted(a["outcome"].dropna().unique().tolist())
    a = a[a["kind"].isin(["close", "open"])].copy()
    a["imp"] = imp(a["price"])
    n_before = len(a)
    a = a[np.isfinite(a["imp"]) & (a["imp"] > 0) & (a["imp"] < 1)].copy()
    meta["rows_close_open"] = int(n_before)
    meta["rows_valid_imp"] = int(len(a))
    a["pt_date"] = (pd.to_datetime(a["commence_time"], utc=True)
                    .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))

    piv = a.pivot_table(index=["event_id", "player", "market", "point", "kind", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="mean").reset_index()
    meta["book_rows_before_pair"] = int(len(piv))
    pair = piv.dropna(subset=["Over", "Under"]).copy()
    pair["p_over"] = pair["Over"] / (pair["Over"] + pair["Under"])
    meta["book_pairs"] = int(len(pair))
    meta["book_pairs_by_market_kind"] = {f"{k[0]}|{k[1]}": int(v)
                                         for k, v in pair.groupby(["market", "kind"]).size().items()}

    def main_line(part):
        g = part.groupby(["event_id", "player", "market", "point"]).agg(
            nbooks=("bookmaker", "nunique"), nrows=("bookmaker", "size")).reset_index()
        g = g.sort_values(["event_id", "player", "market", "nbooks", "nrows", "point"],
                          ascending=[True, True, True, False, False, True])
        return g.groupby(["event_id", "player", "market"]).head(1).copy()

    close_mp = main_line(pair[pair["kind"] == "close"])
    open_mp = main_line(pair[pair["kind"] == "open"])
    meta["close_modal_rows"] = int(len(close_mp))
    meta["close_modal_events"] = int(close_mp["event_id"].nunique())
    meta["open_modal_rows"] = int(len(open_mp))
    meta["open_modal_events"] = int(open_mp["event_id"].nunique())
    meta["close_modal_by_market"] = {k: {"rows": int(len(v)), "events": int(v["event_id"].nunique())}
                                     for k, v in close_mp.groupby("market")}
    meta["open_modal_by_market"] = {k: {"rows": int(len(v)), "events": int(v["event_id"].nunique())}
                                    for k, v in open_mp.groupby("market")}
    meta["close_modal_point_dist"] = {k: {str(float(p)): int(c) for p, c in v["point"].value_counts().sort_index().items()}
                                      for k, v in close_mp.groupby("market")}
    meta["open_modal_point_dist"] = {k: {str(float(p)): int(c) for p, c in v["point"].value_counts().sort_index().items()}
                                     for k, v in open_mp.groupby("market")}

    cm = close_mp.merge(pair[pair["kind"] == "close"], on=["event_id", "player", "market", "point"], how="left")
    agg = cm.groupby(["event_id", "player", "market", "point"]).agg(
        p_raw=("p_over", "median"),
        disp=("p_over", lambda x: float(np.std(x, ddof=1)) if len(x) >= 2 else np.nan),
        nbooks=("bookmaker", "nunique")).reset_index()
    meta["agg_rows"] = int(len(agg))
    meta["agg_events"] = int(agg["event_id"].nunique())
    meta["nbooks_dist"] = {str(int(k)): int(v) for k, v in agg["nbooks"].value_counts().sort_index().items()}
    ev = a.groupby("event_id").agg(commence=("commence_time", "first"),
                                   home=("home_team", "first"),
                                   away=("away_team", "first"),
                                   pt_date=("pt_date", "first")).reset_index()
    meta["events"] = int(ev["event_id"].nunique())
    meta["pt_date_events"] = {k: int(v) for k, v in ev["pt_date"].value_counts().sort_index().items()}
    meta["home_away_unique_events"] = int(ev[["home", "away"]].drop_duplicates().shape[0])
    meta["p_raw_summary"] = {
        "mean": float(agg["p_raw"].mean()), "sd": float(agg["p_raw"].std(ddof=1)),
        "median": float(agg["p_raw"].median()), "min": float(agg["p_raw"].min()),
        "max": float(agg["p_raw"].max()),
    }
    meta["p_raw_summary_by_market"] = {
        k: {"mean": float(v["p_raw"].mean()), "sd": float(v["p_raw"].std(ddof=1)),
            "min": float(v["p_raw"].min()), "max": float(v["p_raw"].max()), "n": int(len(v))}
        for k, v in agg.groupby("market")}
    disp = agg["disp"].dropna()
    meta["disp"] = {"nonmissing": int(len(disp)), "mean": float(disp.mean()),
                    "sd": float(disp.std(ddof=1)), "median": float(disp.median()),
                    "min": float(disp.min()), "max": float(disp.max())}
    # open modal at same point
    om = open_mp.merge(pair[pair["kind"] == "open"], on=["event_id", "player", "market", "point"], how="left")
    oagg = om.groupby(["event_id", "player", "market", "point"]).agg(
        open_nv=("p_over", "median")).reset_index()
    j = agg.merge(oagg, on=["event_id", "player", "market", "point"], how="left")
    j["prob_drift"] = j["p_raw"] - j["open_nv"]
    pd_ = j["prob_drift"].dropna()
    meta["open_same_point_nonmissing"] = int(len(pd_))
    meta["open_same_point_by_market"] = {k: int(v) for k, v in j.loc[j["open_nv"].notna()].groupby("market").size().items()}
    meta["prob_drift"] = {"nonmissing": int(len(pd_)), "mean": float(pd_.mean()),
                          "sd": float(pd_.std(ddof=1)), "min": float(pd_.min()),
                          "max": float(pd_.max())}
    meta["close_modal_pt_date_events"] = {
        k: int(v) for k, v in close_mp[["event_id"]].drop_duplicates()
        .merge(ev[["event_id", "pt_date"]], on="event_id", how="left")
        .groupby("pt_date")["event_id"].nunique().items()}
    meta["close_modal_pt_date_rows"] = {
        k: int(v) for k, v in close_mp.merge(ev[["event_id", "pt_date"]], on="event_id", how="left")
        .groupby("pt_date").size().items()}
    meta["players_per_event_max"] = int(agg.groupby(["event_id", "market"])["player"].nunique().max())
    (ROUND / "preflight_584.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
