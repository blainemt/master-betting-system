#!/usr/bin/env python3
"""Round 581 metadata-only preflight: 2026-27 sharp bookmaker tape NHL main-line
player props (close + open, Over/Under two-sided devig). No outcome join, no fit."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
MAIN = ["player_points", "player_shots_on_goal", "player_assists", "player_goals"]


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def main():
    s = pd.read_parquet(TAPE, columns=["sport", "kind", "market", "player", "point", "snapshot_ts",
                                       "commence_time", "bookmaker", "price", "outcome", "event_id",
                                       "home_team", "away_team"])
    n = s[(s["sport"] == "nhl") & (s["market"].isin(MAIN)) & (s["kind"].isin(["close", "open"]))].copy()
    n["imp"] = imp(n["price"])
    piv = n.pivot_table(index=["event_id", "player", "market", "point", "kind", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Over", "Under"])
    piv["p_over"] = piv["Over"] / (piv["Over"] + piv["Under"])

    def main_line(part):
        g = part.groupby(["event_id", "player", "market", "point"]).agg(
            nbooks=("bookmaker", "nunique"), nrows=("bookmaker", "size")).reset_index()
        g = g.sort_values(["event_id", "player", "market", "nbooks", "nrows", "point"],
                          ascending=[True, True, True, False, False, True])
        return g.groupby(["event_id", "player", "market"]).head(1).copy()

    close_mp = main_line(piv[piv["kind"] == "close"])
    open_mp = main_line(piv[piv["kind"] == "open"])

    cm = close_mp.merge(piv[piv["kind"] == "close"], on=["event_id", "player", "market", "point"], how="left")
    agg = cm.groupby(["event_id", "player", "market", "point"]).agg(
        p_raw=("p_over", "median"),
        disp=("p_over", lambda x: float(np.std(x, ddof=1)) if len(x) >= 2 else np.nan),
        nbooks=("bookmaker", "nunique")).reset_index()

    om = open_mp.merge(piv[piv["kind"] == "open"], on=["event_id", "player", "market", "point"], how="left")
    oagg = om.groupby(["event_id", "player", "market", "point"]).agg(
        open_nv=("p_over", "median")).reset_index()

    agg = agg.merge(oagg, on=["event_id", "player", "market", "point"], how="left")
    agg["prob_drift"] = agg["p_raw"] - agg["open_nv"]
    op = open_mp[["event_id", "player", "market", "point"]].rename(columns={"point": "open_point"})
    agg = agg.merge(op, on=["event_id", "player", "market"], how="left")
    agg["line_move"] = agg["point"] - agg["open_point"]

    ev = agg[["event_id"]].drop_duplicates().merge(
        s[(s["sport"] == "nhl") & (s["market"].isin(MAIN)) & (s["kind"] == "close")]
        .groupby("event_id").agg(commence=("commence_time", "first"), home=("home_team", "first"),
                                 away=("away_team", "first")).reset_index(),
        on="event_id", how="left")
    ev["pt_date"] = (pd.to_datetime(ev["commence"], utc=True) - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")
    agg = agg.merge(ev, on="event_id", how="left")

    # agreement of modal close point with the open modal point
    agg["same_point_as_open"] = (agg["point"] == agg["open_point"])

    def desc(v):
        v = pd.to_numeric(v, errors="coerce").dropna()
        if len(v) == 0:
            return {"n": 0}
        return {"n": int(len(v)), "mean": float(v.mean()), "sd": float(v.std(ddof=0)),
                "min": float(v.min()), "median": float(v.median()), "max": float(v.max())}

    meta = {
        "tape_rows_nhl_main_close_open": int(len(n)),
        "book_pair_rows": int(len(piv)),
        "close_modal_lines": int(len(close_mp)),
        "open_modal_lines": int(len(open_mp)),
        "events": int(agg["event_id"].nunique()),
        "pt_date_events": {k: int(v) for k, v in ev.groupby("pt_date")["event_id"].nunique().items()},
        "modal_rows_by_market": {k: int(v) for k, v in agg.groupby("market").size().items()},
        "events_by_market": {k: int(v) for k, v in agg.groupby("market")["event_id"].nunique().items()},
        "modal_point_by_market": {k: {str(p): int(c) for p, c in v.value_counts().sort_index().items()}
                                  for k, v in agg.groupby("market")["point"]},
        "factor_describe": {
            "p_raw": desc(agg.p_raw), "disp": desc(agg.disp), "nbooks": desc(agg.nbooks),
            "open_nv": desc(agg.open_nv), "prob_drift": desc(agg.prob_drift),
            "line_move": desc(agg.line_move), "point": desc(agg.point),
        },
        "disp_nonmissing_rows": int(agg.disp.notna().sum()),
        "prob_drift_nonmissing_rows": int(agg.prob_drift.notna().sum()),
        "prob_drift_nonmissing_by_market": {k: int(v) for k, v in
                                            agg[agg.prob_drift.notna()].groupby("market").size().items()},
        "same_point_as_open_rows": int(agg.same_point_as_open.sum()),
        "same_point_as_open_by_market": {k: int(v) for k, v in
                                         agg.groupby("market")["same_point_as_open"].sum().items()},
        "nbooks_dist": {str(k): int(v) for k, v in agg.nbooks.value_counts().sort_index().items()},
        "open_events_by_market": {k: int(v) for k, v in open_mp.groupby("market")["event_id"].nunique().items()},
    }
    (ROUND / "preflight_581.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
