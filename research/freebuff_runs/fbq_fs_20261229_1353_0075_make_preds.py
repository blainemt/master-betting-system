#!/usr/bin/env python3
"""Build primary-variant raw predictions for frozen_evaluator.py (F3 real Kalshi asks)."""
import numpy as np, pandas as pd
from pathlib import Path
BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_1353_0075_work"
k = pd.read_csv(WORK / "kalshi_spread_all.csv")
k["date"] = k["slate_date"].astype(str)
yes = k[k["side"].eq("yes")].copy()
yes["mid"] = np.where((yes["yes_bid"] > 0) & (yes["yes_ask"] < 1) & (yes["yes_bid"] <= yes["yes_ask"]),
                      (yes["yes_bid"] + yes["yes_ask"]) / 2.0, np.nan)
g = yes.dropna(subset=["mid"]).copy()
g["dist"] = (g["mid"] - 0.5).abs()
main = (g.sort_values(["event_ticker", "dist", "line"]).groupby("event_ticker").first().reset_index()
        [["event_ticker", "team_code", "line"]].rename(columns={"team_code": "main_team_code", "line": "main_line"}))
k = k.merge(main, on="event_ticker", how="left")
k["is_fav_team"] = k["team_code"].eq(k["main_team_code"])
k["width_ok"] = pd.to_numeric(k["spread_width"], errors="coerce").le(0.06 + 1e-9)
k["is_fav_cushion"] = (k["is_fav_team"] & pd.to_numeric(k["line"], errors="coerce").lt(k["main_line"])
                       & k["width_ok"] & pd.to_numeric(k["main_line"], errors="coerce").ge(6.5))
k["side"] = k["side"].astype(str).str.lower()
k["settled"] = pd.to_numeric(k["settled"], errors="coerce").fillna(0).astype(int)
prim = k[(k["side"].eq("yes")) & k["is_fav_cushion"] & k["settled"].eq(1)
         & k["ask"].between(0.85, 0.95, inclusive="both")].copy()
preds = pd.DataFrame({
    "outcome": prim["hit"].astype(int).values,
    "date": prim["date"].values,
    "p_market": prim["ask"].astype(float).values,
    "fee_type": "taker",
    "split": "test",
    "gid": prim["event_ticker"].astype(str).values,
})
preds.to_csv(WORK / "fbq_fs_20261229_1353_0075_primary_preds.csv", index=False)
print("rows", len(preds), "hit", preds["outcome"].mean(), "ask", preds["p_market"].mean())
