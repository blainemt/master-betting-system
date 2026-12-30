#!/usr/bin/env python3
"""Compact reference tables for GB200-011 report (NHL only, no holdout selection)."""
import json
from pathlib import Path
import pandas as pd
import numpy as np

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_011_nhl_c_frontier_work")

legs = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
rd = legs[(legs.sport == "nhl") & (legs.is_holdout == 0) & (legs.live != True)].copy()
hold = legs[(legs.sport == "nhl") & (legs.is_holdout == 1) & (legs.live != True)].copy()
kal = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kd = kal[kal.sport == "NHL"].copy()

edges = [0.80, 0.82, 0.85, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98, 1.001]


def band_table(d, pc, hc, label, gamecol):
    d = d.copy()
    d["band"] = pd.cut(d[pc], edges, right=False)
    rows = []
    for b, g in d.groupby("band", observed=True):
        if len(g) == 0:
            continue
        rows.append({"source": label, "band": str(b), "n": int(len(g)),
                     "hit": round(float(g[hc].mean()), 4),
                     "price": round(float(g[pc].mean()), 4),
                     "edge": round(float(g[hc].mean() - g[pc].mean()), 4),
                     "games": int(g[gamecol].nunique())})
    return rows


rows = []
rows += band_table(rd, "price", "hit", "real_pregame_discovery", "game_key")
rows += band_table(kd, "ask", "outcome_hit", "kalshi_85_95_universe", "game")
rows += band_table(hold, "price", "hit", "real_pregame_holdout", "game_key")
pd.DataFrame(rows).to_csv(WORK / "band_baseline.csv", index=False)

# 80-95 band per-leg breakdown (priority: per-leg accuracy in the 80-95% band)
def breakdown(d, pc, hc, label, gamecol):
    x = d[(d[pc] >= 0.80) & (d[pc] < 0.95)].copy()
    x["edge"] = x[hc].astype(float) - x[pc].astype(float)
    out = []

    def add(group, level, g):
        if len(g) == 0:
            return
        out.append({"dataset": label, "group": group, "level": str(level), "n": int(len(g)),
                    "hits": int(g[hc].sum()), "hit": round(float(g[hc].mean()), 4),
                    "price": round(float(g[pc].mean()), 4),
                    "edge": round(float(g["edge"].mean()), 4),
                    "games": int(g[gamecol].nunique())})

    add("all", "0.80-0.95", x)
    for col, nm in [("mtype2", "market"), ("side", "side"), ("live", "live"), ("b2b", "b2b")]:
        if col in x.columns:
            for lv, g in x.groupby(x[col].astype(str), dropna=False):
                add(nm, lv, g)
    # price sub-bands
    for lo, hi in zip([0.80, 0.85, 0.90], [0.85, 0.90, 0.95]):
        add("price_band", f"[{lo:.2f},{hi:.2f})", x[(x[pc] >= lo) & (x[pc] < hi)])
    return out


brows = []
brows += breakdown(rd, "price", "hit", "real_pregame_discovery", "game_key")
brows += breakdown(hold, "price", "hit", "real_pregame_holdout", "game_key")
brows += breakdown(kd, "ask", "outcome_hit", "kalshi_85_95_universe", "game")
pd.DataFrame(brows).to_csv(WORK / "leg_80_95_breakdown.csv", index=False)

# historical fs_parlay_legs NHL reference (book_contract price; descriptive only)
fs = pd.read_parquet(BASE / "inputs/fs_parlay_legs.parquet",
                     columns=["sport", "season", "date", "market", "ask", "fair", "hit", "price_source"])
f = fs[fs.sport == "NHL"]
ref = {
    "nhl_rows": int(len(f)),
    "seasons": f.season.value_counts().to_dict(),
    "date_min": str(f.date.min()),
    "date_max": str(f.date.max()),
    "price_source": f.price_source.value_counts().to_dict(),
    "fair_equals_ask_frac": round(float((f["fair"].round(6) == f["ask"].round(6)).mean()), 4),
    "markets": f.market.value_counts().to_dict(),
    "ask_ge_080": int((f.ask >= 0.80).sum()),
    "ask_ge_085": int((f.ask >= 0.85).sum()),
    "ask_ge_090": int((f.ask >= 0.90).sum()),
    "ask_max": round(float(f.ask.max()), 4),
    "ask_ge_080_by_season": {
        s: {"n": int(len(g)), "hit": round(float(g.hit.mean()), 4),
            "ask_mean": round(float(g.ask.mean()), 4)}
        for s, g in f[f.ask >= 0.80].groupby("season")
    },
}
with open(WORK / "hist_reference.json", "w") as fh:
    json.dump(ref, fh, indent=1)
print("band rows", len(rows), "breakdown rows", len(brows))
print(json.dumps(ref, indent=1))
