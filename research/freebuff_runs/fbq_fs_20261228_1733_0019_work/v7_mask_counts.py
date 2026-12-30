#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 v7 -- pre-ROI mask row counts (counts only, no ROI).

Research only. Reads the read-only entry panel. Prints/writes row counts and
conditioning distributions for the pre-declared v7 masks so thresholds can be
fixed before any ROI is computed.
"""
from __future__ import annotations

import json
import os
import sys

import pandas as pd

WORK = os.path.dirname(os.path.abspath(__file__))
if WORK not in sys.path:
    sys.path.insert(0, WORK)
import run_v6_variants as V6  # noqa: E402

OUT = os.path.join(WORK, "v7", "mask_counts_v7.json")


def main():
    df, wmax, med = V6.load_panel()
    g = df[df["y"].notna()].copy()
    near = g[g["bucket"] == "near"]
    out = {"panel_rows": int(len(df)), "graded": int(len(g)),
           "near_graded": int(len(near)), "dates": int(g["sd"].nunique())}

    c = {}
    c["near_spread_depth0"] = int(((near.market_type == "spread") &
                                   (near.depth == 0)).sum())
    c["near_total_depth0"] = int(((near.market_type == "total") &
                                  (near.depth == 0)).sum())
    for mt in ("spread", "total"):
        c[f"near_{mt}_rank2"] = int(((near.market_type == mt) &
                                     (near.main_line_rank == 2)).sum())
        c[f"near_{mt}_rank3p"] = int(((near.market_type == mt) &
                                      (near.main_line_rank >= 3)).sum())
        ya = pd.to_numeric(near.yes_ask, errors="coerce")
        c[f"near_{mt}_yesask_le_040"] = int(((near.market_type == mt) &
                                             (ya <= 0.40)).sum())
        c[f"near_{mt}_yesask_ge_060"] = int(((near.market_type == mt) &
                                             (ya >= 0.60)).sum())

    # monotonicity: rung harder than its own ladder anchor (line > anchor line)
    # with yes_ask >= anchor yes_ask + 1 full cent
    lad = g[g.market_type.isin(["spread", "total"])].copy()
    lad["teamk"] = lad["team"].fillna("")
    anch = (lad[lad.depth == 0]
            .groupby(["game_key", "market_type", "teamk"])
            .agg(a_line=("line", "min"), a_ask=("yes_ask", "median"))
            .reset_index())
    lad = lad.merge(anch, on=["game_key", "market_type", "teamk"], how="left")
    harder = pd.to_numeric(lad["line"], errors="coerce") > pd.to_numeric(
        lad["a_line"], errors="coerce")
    viol = ((lad.bucket == "near") & harder & lad.a_ask.notna() &
            (lad.yes_ask >= lad.a_ask + 0.01 - 1e-12))
    c["near_harder_with_anchor"] = int(((lad.bucket == "near") &
                                        lad.a_ask.notna() & harder).sum())
    c["near_monotonic_violation"] = int(viol.sum())
    c["viol_by_sport_market"] = {
        f"{k[0]}|{k[1]}": int(v)
        for k, v in lad[viol].groupby(["sport", "market_type"]).size().items()}
    c["viol_by_sport"] = {k: int(v) for k, v in
                          lad[viol].sport.value_counts().items()}

    # moneyline favorite (same construction as v6; load_panel already merged it)
    assert "fav_team" in near.columns, "fav_team missing from load_panel"
    near2 = near
    is_fav = pd.Series([None if pd.isna(ft) else bool(t == ft)
                        for t, ft in zip(near2["team"], near2["fav_team"])],
                       index=near2.index)
    c["near_spread_fav"] = int(((near2.market_type == "spread") &
                                is_fav.eq(True)).sum())
    c["nfl_near_spread_fav"] = int(((near2.sport == "NFL") &
                                    (near2.market_type == "spread") &
                                    is_fav.eq(True)).sum())
    c["nfl_near_spread"] = int(((near2.sport == "NFL") &
                                (near2.market_type == "spread")).sum())
    c["nfl_near_total"] = int(((near2.sport == "NFL") &
                               (near2.market_type == "total")).sum())
    c["nba_near_total"] = int(((near2.sport == "NBA") &
                               (near2.market_type == "total")).sum())
    c["nba_main_total"] = int(((g.sport == "NBA") &
                               (g.market_type == "total") &
                               (g.bucket == "main")).sum())
    sr = pd.to_numeric(g["sigma_ratio"], errors="coerce")
    c["near_sigma_ge_125"] = int(((g.bucket == "near") & (sr >= 1.25)).sum())
    c["near_sigma_le_075"] = int(((g.bucket == "near") & (sr <= 0.75)).sum())

    # home/away for pro sports (panel_games has home_team codes)
    pg = pd.read_parquet(os.path.join(WORK, "..", "matchup_rating_work",
                                      "panel_games.parquet"),
                         columns=["game_key", "home_team", "away_team"])
    assert pg["game_key"].isin(near["game_key"]).mean() > 0.9, "game_key mismatch"
    n3 = near2.merge(pg, on="game_key", how="left")
    c["near_spread_home"] = int(((n3.market_type == "spread") &
                                 n3.team.eq(n3.home_team)).sum())
    c["near_spread_away"] = int(((n3.market_type == "spread") &
                                 n3.team.eq(n3.away_team)).sum())
    c["near_spread_home_missing"] = int((n3.market_type == "spread").sum() -
                                        c["near_spread_home"] -
                                        c["near_spread_away"])
    c["pro_near_spread"] = int(n3[n3.sport.isin(["NBA", "NFL", "NHL"]) &
                                  (n3.market_type == "spread")].shape[0])
    c["nba_near_spread_home"] = int(((n3.sport == "NBA") &
                                     (n3.market_type == "spread") &
                                     n3.team.eq(n3.home_team)).sum())
    c["nfl_near_spread_home"] = int(((n3.sport == "NFL") &
                                     (n3.market_type == "spread") &
                                     n3.team.eq(n3.home_team)).sum())
    out["counts"] = c
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
