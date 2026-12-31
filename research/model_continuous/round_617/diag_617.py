#!/usr/bin/env python3
"""Tiny diagnostic: reproduce verifier's consensus rebuild and locate the
main_rung / rung_distance mismatch vs preflight panel_617.parquet."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
OUT.mkdir(parents=True, exist_ok=True)


def _find(name):
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
        if (base / name).exists():
            return base / name
        hits = list(base.rglob(name))
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


def main():
    print("versions", pd.__version__, np.__version__, flush=True)
    raw = pd.read_parquet(_find("alt_spreads_617_extract.parquet"))
    raw["price"] = pd.to_numeric(raw["price"], errors="coerce")
    raw["point"] = pd.to_numeric(raw["point"], errors="coerce")
    p = raw["price"].to_numpy(float)
    imp = np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))
    ok = np.isfinite(imp) & (imp > 0) & (imp < 1)
    raw = raw[ok].copy()
    raw["imp"] = imp[ok]
    raw["L"] = np.where(raw["side"].astype(str).to_numpy() == "home",
                        raw["point"].to_numpy(float), -raw["point"].to_numpy(float))
    keys = ["sport", "event_id", "home_team", "away_team", "pt_date",
            "commence_time", "bookmaker", "L"]
    g = raw.groupby(keys + ["side"], as_index=False)["imp"].mean()
    h = g[g["side"] == "home"][keys + ["imp"]].rename(columns={"imp": "imp_h"})
    a = g[g["side"] == "away"][keys + ["imp"]].rename(columns={"imp": "imp_a"})
    bp = h.merge(a, on=keys, how="inner")
    bp = bp[(bp["imp_h"] > 0) & (bp["imp_a"] > 0)].copy()
    bp["p_book"] = bp["imp_h"] / (bp["imp_h"] + bp["imp_a"])
    ck = ["sport", "event_id", "home_team", "away_team", "pt_date", "commence_time", "L"]
    grp = bp.groupby(ck, as_index=False)
    con = grp.agg(p_raw=("p_book", "median"), n_books=("bookmaker", "nunique")).reset_index(drop=True)
    con = con.rename(columns={"L": "rung"})
    kk = con[["sport", "event_id", "rung", "p_raw"]].copy()
    kk["ad"] = (kk["p_raw"] - 0.5).abs()
    kk["ar"] = kk["rung"].abs()
    kk = kk.sort_values(["sport", "event_id", "ad", "ar", "rung"])
    mn = kk.groupby(["sport", "event_id"], as_index=False).head(1)[
        ["sport", "event_id", "rung"]].rename(columns={"rung": "main_rung"})
    chk_sizes = mn.groupby(["sport", "event_id"]).size()
    print("mn rows", len(mn), "max per event", int(chk_sizes.max()),
          "events", int(chk_sizes.size), flush=True)
    pf = pd.read_parquet(_find("panel_617.parquet"),
                         columns=["sport", "event_id", "rung", "p_raw", "main_rung",
                                  "rung_distance"])
    mm = pf[["sport", "event_id", "rung", "main_rung"]].drop_duplicates(
        ["sport", "event_id"]).merge(mn, on=["sport", "event_id"], how="left",
                                     suffixes=("_pf", "_mn"))
    mm["diff"] = (mm["main_rung_pf"] - mm["main_rung_mn"]).abs()
    bad = mm[mm["diff"] > 1e-9]
    print("events", len(mm), "mismatch", len(bad), flush=True)
    cols = ["event_id", "main_rung_pf", "main_rung_mn"]
    print(bad[cols].head(15).to_string(), flush=True)
    # inspect a few mismatching events: show rows near 0.5 in both pf and rebuilt con
    for ev in bad["event_id"].head(3).tolist():
        print("--- ev", ev, flush=True)
        s1 = pf[pf["event_id"] == ev].sort_values("rung")
        s1 = s1.assign(ad=(s1["p_raw"] - 0.5).abs()).sort_values(["ad", "rung"]).head(6)
        s2 = con[con["event_id"] == ev].sort_values("rung")
        s2 = s2.assign(ad=(s2["p_raw"] - 0.5).abs()).sort_values(["ad", "rung"]).head(6)
        print("PF:", s1[["rung", "p_raw", "ad", "main_rung"]].to_string(), flush=True)
        print("MN:", s2[["rung", "p_raw", "ad"]].to_string(), flush=True)
        # check p_raw max abs diff pf vs con on this event
        j = pf[pf["event_id"] == ev].merge(con[con["event_id"] == ev],
                                           on=["sport", "event_id", "rung"],
                                           suffixes=("_pf", "_con"))
        print("p_raw maxdiff", float((j["p_raw_pf"] - j["p_raw_con"]).abs().max()) if len(j) else None,
              "rows", len(j), flush=True)


if __name__ == "__main__":
    main()
